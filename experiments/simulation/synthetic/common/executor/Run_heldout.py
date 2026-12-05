import os as _mf_os
MF_ON=_mf_os.environ.get('EBAR_MF','1')=='1'   # mode WC moves a UE first (mf_* methods); "0": such a request is refused 'ride_ineligible'
MK_ON=_mf_os.environ.get('EBAR_MK','1')=='1'   # mode WC re-plans other UEs' reservations to admit a refused handover (mk_* methods, account_code/nr_ebar_room.c); "0": the request stays refused
import ctypes as _mk_C
_MK_N=256;_MK_O=(_mk_C.c_uint64*_MK_N)();_MK_A=(_mk_C.c_uint64*_MK_N)();_MK_B=(_mk_C.c_uint64*_MK_N)()
MF_ENVELOPE=800   # the move's declared envelope (ms), = bridge model_book envelope
class Run:
 def __init__(self,trace,mode,due,cap):
  self.trace=trace;self.mode=mode;self.due=due;self.cap=cap;self.m=L.model_new(cap,trace["C_start"])
  self.events=[];self.seq=0;self.t=0;self.keys={};self.reqs={};self.pending=[None]*7;self.pos=['A']*7;self.busy=[False]*7
  self.rows=[];self.proc=[];self.ord=1000000;self.peak=0;self.key_failures=[];self.first_broken=None;self.watchdog_results=[]
  self.mf=MF_ON and mode=='WC';self.mstat=collections.Counter()
  self.mk=MK_ON and mode=='WC';self.mkstat=collections.Counter()
  for k in trace['keys']:self.push(k['t'],2,'key',dict(k))
  for r in trace['requests']:self.push(r['t'],3,'request',dict(r))
 def push(self,t,pri,kind,data):
  self.seq+=1;heapq.heappush(self.events,(t,pri,self.seq,kind,data))
 def c(self,name,*args):return getattr(L,'model_'+name)(self.m,*args)
 def satisfy(self,u):
  for r in self.reqs.values():
   if r['u']==u and r.get('satisfied') is None and r['t']<=self.t<=r['expires'] and self.pos[u]==r['target']:
    r['satisfied']=self.t;r['at_arrival']=self.t==r['t'];r['actual_target']=self.pos[u]
 def start(self,k,r):
  u=k['u'] if k else r['u'];ride=bool(k and r)
  if k:
   rc=self.c('authorize',u,k['id'],self.t,int(ride))
  else:
   self.ord+=1;rc=self.c('book',u,self.ord,self.t)
  if rc==5 and self.mk and r is not None and self.mk_room(u,k['id'] if ride else self.ord,ride):rc=0
  if rc:return rc
  # These are pre-drawn environment outcomes, never supplied to the policy.
  service=r['f1_service'] if r else k['sc_service'];tail=r['tail'] if r else k['tail']
  p=dict(u=u,op=k['id'] if k else self.ord,key=k['id'] if k else None,request=r['id'] if r else None,
         kind='ride' if ride else 'ordinary' if r else 'samecell',start=self.t,q=self.t+service,z=self.t+service+tail,
         source=self.pos[u],target=r['target'] if r else self.pos[u])
  self.proc.append(p);self.busy[u]=True
  if k:k.update(authorized=self.t,carrier=p['kind'])
  self.push(p['q'],0,'confirm',p);self.push(p['z'],0,'release',p)
  return 0
 def try_request(self,r):
  if r.get('satisfied') is not None:return
  u=r['u'];
  if not self.busy[u]:self.satisfy(u)
  if r.get('satisfied') is not None:return
  # All modes use the declared 500ms service budget, not the hidden duration.
  if self.t+500>r['expires']:r['last_refusal']='insufficient_validity';return
  reason=None;rc=None;k=self.pending[u]
  if self.busy[u]:reason='process_in_flight'
  elif k and self.c('phase',u,k['id'])==1:
   if self.mode=='WC' and r['eligible']:
    rc=self.start(k,r);reason=None if rc==0 else 'ride_core_'+str(rc)
    r['ride_attempts']=r.get('ride_attempts',0)+1
    if rc:r['ride_refusals']=r.get('ride_refusals',0)+1
   else:reason='source_protection' if self.mode!='WC' else self.mf_move(k,r) if self.mf else 'ride_ineligible'
  else:
   rc=self.start(None,r);reason=None if rc==0 else 'ordinary_core_'+str(rc)
  r['attempts']=r.get('attempts',0)+1
  if reason:
   r['refusals']=r.get('refusals',0)+1;r['last_refusal']=reason
   if self.t+100<=r['expires']:self.push(self.t+100,4,'retry',r)
  else:r['dispatched']=self.t
 # ---------------- mode WC: a request that cannot carry the UE's accepted refresh moves the UE first with the current key;
 # ---------------- reached only when self.mf (mode WC and EBAR_MF=1) ----------------
 def mf_move(self,k,r):
  """A request of u that cannot carry u's ARMED accepted refresh k (not eligible; with EBAR_MF=0 it is refused
  'ride_ineligible'):  1. k moved before and that move is not yet released and requalified -> 'relocation_pending';
  2. now + 800 > k's planned start (model_due) -> 'relocation_near_due';  3. the request starts as an ordinary
  handover exactly as the ordinary branch does (start(None,r): model_book = the account's joint ordinary booking,
  k's reservation stays installed); rc != 0 -> 'relocation_core_<rc>'.  A refused request retries every 100 ms as
  before.  k's planned start is never changed."""
  u=r['u']
  if k.get('mf_moved') and not k.get('mf_requalified'):reason='relocation_pending'
  elif self.t+MF_ENVELOPE>self.c('due',u,k['id']):reason='relocation_near_due'
  else:
   rc=self.start(None,r)
   if rc:reason='relocation_core_'+str(rc)
   else:
    p=self.proc[-1];p['mf_key']=k['id']
    k['mf_moved']=True;k['mf_requalified']=False;k['mf_n_moves']=k.get('mf_n_moves',0)+1
    r['mf_moved']=True;self.mstat['moves_admitted']+=1
    return None
  self.mstat['refused_attempts_'+reason]+=1
  mr=r.setdefault('mf_reasons',{});mr[reason]=mr.get(reason,0)+1
  return reason
 def mf_release(self,p):
  """After the move's release handling: requalified if the booking is RELEASED (ord_state 2) and k is ARMED;
  then a further move may be admitted.  If k's planned start has already passed and the UE is free, the
  dedicated refresh starts at once (counted; rule 2 should prevent it)."""
  k=self.keys[p['mf_key']];u=p['u']
  if self.c('ord_state',u,p['op'])!=2:self.mstat['requalify_source_not_released']+=1;return
  if self.c('phase',u,k['id'])!=1:self.mstat['requalify_task_not_armed']+=1;return
  self.mstat['requalified']+=1;k['mf_requalified']=True
  if self.t>=self.c('due',u,k['id']):
   self.mstat['due_passed_at_release']+=1
   if not self.busy[u]:
    rc=self.start(k,None);self.mstat['start_after_move_rc'+str(rc)]+=1
    if rc:self.key_failures.append(dict(id=k['id'],at=self.t,rc=rc))
 def mf_counters(self,accepted):
  ms=self.mstat;mv=[k for k in accepted if k.get('mf_moved')];reqs=list(self.reqs.values())
  car=sum(k.get('carrier')=='ride' for k in mv);ded=sum(k.get('carrier')=='samecell' for k in mv)
  return dict(moves_admitted=ms.get('moves_admitted',0),keys_moved=len(mv),
   keys_moved_twice_or_more=sum(k.get('mf_n_moves',0)>=2 for k in mv),
   refused_attempts={kk[len('refused_attempts_'):]:v for kk,v in sorted(ms.items()) if kk.startswith('refused_attempts_')},
   requests_refused=sum(bool(r.get('mf_reasons')) for r in reqs),
   requests_refused_never_dispatched=sum(bool(r.get('mf_reasons')) and 'dispatched' not in r for r in reqs),
   carried_after_move=car,dedicated_after_move=ded,no_refresh_after_move=len(mv)-car-ded,
   timely_after_move=sum(k.get('confirmed',10**20)<=k['t']+getattr(self,'D',3100) for k in mv),
   requalified=ms.get('requalified',0),requalify_source_not_released=ms.get('requalify_source_not_released',0),
   requalify_task_not_armed=ms.get('requalify_task_not_armed',0),
   timer_blocked=ms.get('timer_blocked_while_moving',0),due_passed_at_release=ms.get('due_passed_at_release',0),
   start_after_move={kk[len('start_after_move_'):]:v for kk,v in sorted(ms.items()) if kk.startswith('start_after_move_')})
 # ---------------- mode WC: a handover refused only because of other UEs' reservations that have not started is
 # ---------------- admitted by re-planning them; reached only when self.mk (mode WC and EBAR_MK=1) ----------------
 def mk_room(self,u,op,ride):
  """The account answered DL_CAPACITY to P (takeover if ride, else the ordinary booking op).  model_room_admit
  (account_code/nr_ebar_room.c) re-plans other UEs' reservations that have not started inside their own windows and admits P in the
  same step, or changes nothing.  On admission each re-planned task gets its new planned start and a new timer."""
  if not getattr(L,'_mk_bound',False):
   P=_mk_C.POINTER(_mk_C.c_uint64)
   L.model_room_admit.argtypes=[_mk_C.c_void_p,_mk_C.c_uint64,_mk_C.c_uint64,_mk_C.c_int,_mk_C.c_uint64,P,P,P,_mk_C.c_uint64]
   L.model_room_admit.restype=_mk_C.c_int;L._mk_bound=True
  tag='ride' if ride else 'ord';self.mkstat['refused_'+tag]+=1
  n=L.model_room_admit(self.m,u,op,int(ride),self.t,_MK_O,_MK_A,_MK_B,_MK_N)
  if n<=0:return False
  self.mkstat['admitted_'+tag]+=1;self.mkstat['moves']+=n
  for i in range(n):
   x=self.keys[_MK_O[i]];old=_MK_A[i];new=_MK_B[i]
   x.setdefault('mk_first_due',old);x['due']=new;x['mk_gen']=x.get('mk_gen',0)+1;x['mk_n']=x.get('mk_n',0)+1
   self.mkstat['moves_earlier']+=new<old
   self.push(new+x['jitter'],1,'timer',x)
  return True
 def mk_counters(self,accepted):
  ms=self.mkstat;mv=[k for k in accepted if k.get('mk_n')];D=getattr(self,'D',3100)
  return dict(refused_ride=ms.get('refused_ride',0),refused_ord=ms.get('refused_ord',0),
   admitted_ride=ms.get('admitted_ride',0),admitted_ord=ms.get('admitted_ord',0),moves=ms.get('moves',0),
   moves_earlier=ms.get('moves_earlier',0),keys_moved=len(mv),keys_moved_twice_or_more=sum(k.get('mk_n',0)>=2 for k in mv),
   moved_timely=sum(k.get('confirmed',10**20)<=k['t']+D for k in mv),
   moved_carried=sum(k.get('carrier')=='ride' for k in mv),moved_dedicated=sum(k.get('carrier')=='samecell' for k in mv),
   stale_timers=ms.get('stale_timer',0))
 def execute(self):
  while self.events:
   self.t,_,_,kind,x=heapq.heappop(self.events)
   wrc=self.c('watchdog',self.t)
   if wrc:self.watchdog_results.append(dict(t=self.t,rc=wrc,kind=kind))
   if kind=='key':
    self.keys[x['id']]=x;u=x['u'];x['due']=self.t+self.due
    if self.busy[u] or self.pending[u]:rc=8
    else:rc=self.c('install',u,x['id'],self.t,x['due'])
    x['accept_rc']=rc;x['accepted']=rc==0
    if not rc:self.pending[u]=x;self.push(x['due']+x['jitter'],1,'timer',x)
   elif kind in ('request','retry'):
    if kind=='request':self.reqs[x['id']]=x
    self.try_request(x)
   elif kind=='timer':
    if self.mk and x.get('mk_gen') and self.t!=x['due']+x['jitter']:self.mkstat['stale_timer']+=1
    elif self.mf and x.get('mf_moved') and self.busy[x['u']] and self.c('phase',x['u'],x['id'])==1:self.mstat['timer_blocked_while_moving']+=1
    elif self.c('phase',x['u'],x['id'])==1:
     rc=self.start(x,None)
     if rc:self.key_failures.append(dict(id=x['id'],at=self.t,rc=rc))
   elif kind=='confirm':
    u=x['u'];self.pos[u]=x['target'];self.satisfy(u)
    if x['key']:
     rc=self.c('confirm',u,x['op'],self.t)
     k=self.keys[x['key']];k['q_observed']=self.t;k['confirm_rc']=rc
     if self.c('confirmed',u,x['op']):k['confirmed']=self.t
   elif kind=='release':
    u=x['u'];rc=self.c('release' if x['key'] else 'ord_release',u,x['op'],self.t)
    x['release_rc']=rc;self.busy[u]=False
    if x['key']:self.pending[u]=None
    if self.mf and x.get('mf_key') is not None:self.mf_release(x)
    # Requests are reconsidered only on their existing fixed retry ticks.
   self.peak=max(self.peak,self.c('inflight',self.t))
   if self.c('broken') and self.first_broken is None:self.first_broken=self.t
  keys=list(self.keys.values());reqs=list(self.reqs.values());accepted=[k for k in keys if k['accepted']]
  served=[r for r in reqs if r.get('satisfied') is not None];unshared=[k for k in accepted if k.get('carrier')=='samecell']
  confirmed=[k for k in accepted if k.get('confirmed',10**20)<=k['t']+3100]
  self.summary=dict(mode=self.mode,due_ms=self.due,K=self.cap,offered_keys=len(keys),accepted_keys=len(accepted),key_on_time=len(confirmed),
   key_accept_rc=dict(collections.Counter(k['accept_rc'] for k in keys)),offered_movements=len(reqs),valid_target_arrivals=len(served),
   requests_ever_refused=sum(r.get('refusals',0)>0 for r in reqs),entry_refusals=sum(r.get('refusals',0) for r in reqs),
   at_arrival_satisfied=sum(r.get('at_arrival',False) for r in reqs),unserved=len(reqs)-len(served),
   ride_attempts=sum(r.get('ride_attempts',0) for r in reqs),ride_refusals=sum(r.get('ride_refusals',0) for r in reqs),
   physical_processes=len(self.proc),samecell_processes=sum(p['kind']=='samecell' for p in self.proc),
   consumed_processes=sum(p['kind']=='ride' for p in self.proc),ordinary_processes=sum(p['kind']=='ordinary' for p in self.proc),
   waiting_without_saving=len(unshared) if self.mode!='ED' else 0,
   unshared_q_o_median_ms=pct([k['confirmed']-k['t'] for k in unshared if 'confirmed' in k],.5),
   all_q_o_median_ms=pct([k['confirmed']-k['t'] for k in accepted if 'confirmed' in k],.5),
   target_delay_median_ms=pct([r['satisfied']-r['t'] for r in served],.5),target_delay_p95_ms=pct([r['satisfied']-r['t'] for r in served],.95),peak=self.peak)
  self.summary.update(C_start=self.trace['C_start'],first_broken_ms=self.first_broken,broken=bool(self.c('broken')),
   service_over_500=sum(p['q']-p['start']>500 for p in self.proc),holding_at_or_over_800=sum(p['z']-p['start']>=800 for p in self.proc),
   observed_late_key=sum(k.get('q_observed',-1)>k['t']+3100 for k in accepted),accepted_without_timely=len(accepted)-len(confirmed),
   offered_keys_after_broken=sum(self.first_broken is not None and k['t']>=self.first_broken for k in keys),
   key_confirm_rc=dict(collections.Counter(k.get('confirm_rc','no_confirmation') for k in accepted)),
   key_on_time_despite_service_over_500=sum(p['key'] is not None and p['q']-p['start']>500 and self.keys[p['key']].get('confirmed',10**20)<=self.keys[p['key']]['t']+3100 for p in self.proc))
  if self.mf:self.summary['mf']=self.mf_counters(accepted)
  L.model_free(self.m);return self