# Executor of the reopening/K study: Run_sens.py of ../../sensitivity with diagnostics added (listed in the second
# block); every decision statement is that of Run_sens.py.  Run_sens.py differs from Run_mrflex.py of ../../mr_flex in:
#  * d_ms (confirmation deadline after the key origin; 3100 in the held-out studies) replaces the literal
#    3100 in the four timeliness tests; breq_ms (the request-side declared service budget,
#    500 in the held-out studies) replaces the literal 500 in try_request's validity test.  The fixed 500
#    of the diagnostic `service_over_500` is unchanged.  B_svc enters only through the bridge
#    (last_authorize = o+d-B_svc, issue_activation_budget = B_svc), never through this file.
#  * diagnostics only (never read by any decision): self.install_source records, for every
#    key install, whether the executor's own per-UE rule refused it (busy / pending) or the
#    core answered (with its code); for a core DL_BUSY (8) refusal, self.core_rc8_failed_on_ue
#    records whether another task of the same UE is FAILED in the core at that instant (a pure
#    ebar_dl_query read through model_phase).
# With d_ms=3100 and breq_ms=500 every decision statement is that of the held-out executor.
#
# Additions of the reopening/K study to Run_sens.py, all diagnostics: no decision statement, no
# event and no mutating core call is added, and the stored records (summary, extra, keys,
# requests, processes, watchdog) keep their fields.  They write only attributes the held-out
# executor never reads (self.core_refusals, self.release_diag, self.stop_intervals, self.rk) and
# use pure reads (model_phase / model_ord_state = ebar_dl_query / ebar_dl_ordinary_query,
# model_broken, and the model_rk_* queries of scripts/bridge_rk_additions.c).  rk_diag=False
# turns them off, for the self-check against a library built from the held-out bridge text.
#  * start(): a refused authorization or booking is counted by kind and code; a booking refused
#    with DL_BUSY is split into 'the UE has a FAILED installed task' and 'holders >= K'.
#  * release events: the core phase (key procedures) or booking state (ordinary) just before the
#    release is delivered, the release code, and whether this release reopened the account
#    (resume_count increased).  Every procedure's release is delivered at its drawn physical
#    time z = start + service + tail, whatever the core did to the task before.
#  * event boundaries: account stop intervals as observed after each event (a stop that begins
#    and ends inside one event is visible only in resume_count).
#  * end of run: resume_count, capacity_stop_only, the FAILED-record / quarantine / holder census,
#    UEs with a FAILED installed task, and the configured cap_k / cap_c / isolation / reopening.
MR_ENVELOPE=800   # EBAR_ORD_ENVELOPE / bridge model_book envelope (ms)
import os as _mf_os
MF_ON=_mf_os.environ.get('EBAR_MF','1')=='1'   # mode WC moves a UE first (mf_* methods); "0": such a request is refused 'ride_ineligible'
MK_ON=_mf_os.environ.get('EBAR_MK','1')=='1'   # mode WC re-plans other UEs' reservations to admit a refused handover (mk_* methods, account_code/nr_ebar_room.c); "0": the request stays refused
import ctypes as _mk_C
_MK_N=256;_MK_O=(_mk_C.c_uint64*_MK_N)();_MK_A=(_mk_C.c_uint64*_MK_N)();_MK_B=(_mk_C.c_uint64*_MK_N)()
MF_ENVELOPE=800   # the move's declared envelope (ms), = MR_ENVELOPE
class Run:
 def __init__(self,trace,mode,due,cap,guard=None,flex=True,d_ms=3100,breq_ms=500,rk_diag=True):
  self.trace=trace;self.mode=mode;self.due=due;self.cap=cap;self.m=L.model_new(cap,trace["C_start"]) if guard is None else L.model_new_g(cap,trace["C_start"],guard)
  self.events=[];self.seq=0;self.t=0;self.keys={};self.reqs={};self.pending=[None]*7;self.pos=['A']*7;self.busy=[False]*7
  self.rows=[];self.proc=[];self.ord=1000000;self.peak=0;self.key_failures=[];self.first_broken=None;self.watchdog_results=[]
  self.mf=MF_ON and mode=='WC';self.mstat=collections.Counter()
  self.mk=MK_ON and mode=='WC';self.mkstat=collections.Counter()
  self.flex=bool(flex);self.mrl=mode in ('MR','MRF')
  self.reloc_reasons=collections.Counter();self.mrf_refusals=collections.Counter();self.mrf_refused_mr_would_admit=0
  self.D=int(d_ms);self.BREQ=int(breq_ms);self.install_source={};self.core_rc8_failed_on_ue={}
  self.rk_diag=bool(rk_diag);self.core_refusals=collections.Counter();self.release_diag=[];self.stop_intervals=[];self.rk_stopped=False;self.rk={}
  self.rk_req=collections.defaultdict(set)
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
  if rc and self.rk_diag:self.rk_refusal('ride' if ride else 'fallback' if k else 'booking',u,rc,r['id'] if r else None)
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
 def rk_refusal(self,kind,u,rc,rid=None):
  """diagnostic only (pure reads): count a core refusal by kind and code, per attempt and per
  distinct request.  A booking refused DL_BUSY is split by the core's own order: an installed
  FAILED task of the same UE refuses first (isolation on); otherwise it is the holders >= K
  gate (the executor never books for a UE that is busy, so the one-live-booking-per-UE rule
  cannot answer)."""
  sub=''
  if rc==8 and kind=='booking':
   sub='_failed_on_ue' if any(kk['u']==u and kk.get('accepted') and self.c('phase',u,kk['id'])==4 for kk in self.keys.values()) else '_holders'
  self.core_refusals[kind+'_rc'+str(rc)+sub]+=1
  if rid is not None:self.rk_req_add(kind+'_rc'+str(rc)+sub,rid)
 def rk_req_add(self,label,rid):
  """diagnostic only: the distinct requests that met a refusal of this label."""
  if self.rk_diag:self.rk_req[label].add(rid)
 def try_request(self,r):
  if r.get('satisfied') is not None:return
  u=r['u'];
  if not self.busy[u]:self.satisfy(u)
  if r.get('satisfied') is not None:return
  # All modes use the declared service budget (500 ms in the held-out studies), not the hidden duration.
  if self.t+self.BREQ>r['expires']:r['last_refusal']='insufficient_validity';return
  reason=None;rc=None;k=self.pending[u]
  if self.busy[u]:reason='process_in_flight'
  elif k and self.c('phase',u,k['id'])==1:
   if self.mrl:reason=self.mrf_relocate(k,r) if self.mode=='MRF' and self.flex else self.mr_relocate(k,r)
   elif self.mode=='WC' and r['eligible']:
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
 # ---------------- MR (move-first) additions; reached only in modes MR / MRF ----------------
 def mr_relocate(self,k,r):
  """adapter relocation_admit(): the ARMED task keeps its installed fallback reservation;
  the movement gets its own ordinary booking (joint check against every claim, incl. this
  task's own reservation) and its full envelope must end by the task's current due.
  One relocation per task.  Uses only the declared 800 ms envelope, never the hidden
  service draw.  `eligible` is the same pre-dispatch qualification flag WC uses: an
  ineligible destination cannot carry this task's qualification."""
  u=r['u'];r['relocation_attempts']=r.get('relocation_attempts',0)+1
  if not r['eligible']:reason='relocation_ineligible'
  elif k.get('relocation_used'):reason='relocation_used'
  elif self.t+MR_ENVELOPE>self.c('due',u,k['id']):reason='relocation_near_due'
  else:
   rc=self.start(None,r)
   if rc:reason='relocation_core_'+str(rc);self.rk_req_add('relocation_rc'+str(rc),r['id'])
   else:
    p=self.proc[-1];p['mr_relocation_key']=k['id']
    k['relocation_used']=True;k['relocation_start']=self.t;k['relocation_request']=r['id'];reason=None
  if reason:r['relocation_refusals']=r.get('relocation_refusals',0)+1;self.reloc_reasons[reason]+=1
  return reason
 def mrf_relocate(self,k,r):
  """MR-flex admission (study_plan.json).  Same eligibility flag and one-relocation rule
  as MR.  The envelope-by-due rule is replaced by model_mrf_admit: the movement is
  admitted only if a dedicated refresh can still be placed at some due' in
  [now+800+2*guard, d-B_svc-J] such that the complete claim family (incl. the movement,
  excl. only this task's old reservation) is feasible; the first feasible due' (1 ms steps
  upward) replaces the old reservation atomically with the movement booking.  Otherwise
  'flex_no_plan': the task keeps its original plan and the request is retried exactly as
  after any MR refusal."""
  u=r['u'];r['relocation_attempts']=r.get('relocation_attempts',0)+1
  if not r['eligible']:reason='relocation_ineligible'
  elif k.get('relocation_used'):reason='relocation_used'
  else:
   old=self.c('due',u,k['id']);self.ord+=1;op=self.ord
   new=self.c('mrf_admit',u,k['id'],op,self.t,MR_ENVELOPE);it=self.c('mrf_last_iterations')
   if not new:
    reason='flex_no_plan'
    if it==0:cause='no_candidate_window'
    elif self.c('mrf_last_install_ok')==0:cause='replacement_refused_rc'+str(self.c('mrf_first_install_rc'))
    else:cause='movement_refused_rc'+str(self.c('mrf_last_book_rc'))
    self.mrf_refusals[cause]+=1;self.rk_req_add('mrf_'+cause,r['id'])
    if self.c('mrf_mr_rule_probe',u,k['id'],op,self.t,MR_ENVELOPE):self.mrf_refused_mr_would_admit+=1
   else:
    self.start_booked(r,op)
    p=self.proc[-1];p['mr_relocation_key']=k['id']
    k['relocation_used']=True;k['relocation_start']=self.t;k['relocation_request']=r['id'];reason=None
    k['flex_old_due']=old;k['flex_due']=new;k['flex_iterations']=it;k['due']=new
    if new!=old:self.push(new+k['jitter'],1,'timer',k)
  if reason:r['relocation_refusals']=r.get('relocation_refusals',0)+1;self.reloc_reasons[reason]+=1
  return reason
 def start_booked(self,r,op):
  """start()'s ordinary branch, for a movement model_mrf_admit has already booked."""
  u=r['u']
  service=r['f1_service'];tail=r['tail']
  p=dict(u=u,op=op,key=None,request=r['id'],kind='ordinary',start=self.t,q=self.t+service,z=self.t+service+tail,
         source=self.pos[u],target=r['target'])
  self.proc.append(p);self.busy[u]=True
  self.push(p['q'],0,'confirm',p);self.push(p['z'],0,'release',p)
 def mr_timer(self,x):
  """adapter timer tick: a replaced plan's timer is ignored; the fallback is not
  issued while the relocation is still pending (RELOCATION_PENDING)."""
  if self.t!=x['due']+x['jitter']:x.setdefault('mr_stale_timers',[]).append(self.t);return
  if self.c('phase',x['u'],x['id'])!=1:return
  if self.busy[x['u']]:x.setdefault('mr_fallback_blocked',[]).append(self.t);return
  rc=self.start(x,None)
  if rc:self.key_failures.append(dict(id=x['id'],at=self.t,rc=rc))
 def mr_requalify(self,p):
  """adapter relocation_refresh(): only after the exact ordinary owner's attributed
  release (ledger state RELEASED) and actual arrival (confirm precedes release here),
  requalify the SAME task; then the bounded 1 ms search may advance its due, otherwise
  the old due is kept.  If the (kept) due has already arrived, the same tick issues it.
  MRF: the search is the same model_mr_search, bounded by the task's current due, which
  after an MR-flex admission is due'."""
  k=self.keys[p['mr_relocation_key']];u=p['u'];k['relocation_released']=self.t
  if self.c('ord_state',u,p['op'])!=2:k['requalification']='source_not_released';return
  if self.c('phase',u,k['id'])!=1:k['requalification']='task_not_armed';return
  k['requalification']='requalified';k['requalified_at']=self.t
  old=self.c('due',u,k['id']);new=self.c('mr_search',u,k['id'],self.t)
  k['mr_search_iterations']=self.c('mr_last_iterations')
  if new:
   k['due']=new;k['advanced_from']=old;k['advanced_to']=new
   self.push(new+k['jitter'],1,'timer',k)
  if self.t>=self.c('due',u,k['id']) and self.c('phase',u,k['id'])==1:
   rc=self.start(k,None)
   if rc:self.key_failures.append(dict(id=k['id'],at=self.t,rc=rc))
 def mr_extra(self,accepted):
  names={-1:'collected_done',0:'unarmed',1:'armed',2:'running',3:'done',4:'failed'}
  by_key={k['id']:self.c('phase',k['u'],k['id']) for k in accepted}
  fin=collections.Counter(names.get(v,'unknown') for v in by_key.values())
  x=dict(final_phase=dict(fin),tasks_failed=fin.get('failed',0),authorization_failures=len(self.key_failures),phase_by_key=by_key)
  if self.mrl:
   rel=[k for k in accepted if k.get('relocation_used')]
   x.update(relocations=len(rel),requalified=sum(k.get('requalification')=='requalified' for k in rel),
    requalification_outcomes=dict(collections.Counter(k.get('requalification','pending_at_end') for k in rel)),
    due_advanced=sum('advanced_to' in k for k in rel),
    advance_ms=[k['advanced_from']-k['advanced_to'] for k in rel if 'advanced_to' in k],
    search_iterations=[k['mr_search_iterations'] for k in rel if 'mr_search_iterations' in k],
    relocated_timely=sum(k.get('confirmed',10**20)<=k['t']+self.D for k in rel),
    relocated_failed=sum(names.get(self.c('phase',k['u'],k['id']))=='failed' for k in rel),
    fallback_blocked_by_pending_relocation=sum(bool(k.get('mr_fallback_blocked')) for k in accepted),
    relocation_refusals=sum(r.get('relocation_refusals',0) for r in self.reqs.values()),
    relocation_attempts=sum(r.get('relocation_attempts',0) for r in self.reqs.values()))
   x['relocation_refusal_reasons']=dict(self.reloc_reasons)
   if self.mode=='MRF':
    fr=[k for k in rel if 'flex_due' in k]
    x.update(flex_enabled=self.flex,
     flex_admitted=len(fr),
     flex_beyond_old_due=sum(k['relocation_start']+MR_ENVELOPE>k['flex_old_due'] for k in fr),
     flex_due_later=sum(k['flex_due']>k['flex_old_due'] for k in fr),
     flex_due_earlier=sum(k['flex_due']<k['flex_old_due'] for k in fr),
     flex_due_same=sum(k['flex_due']==k['flex_old_due'] for k in fr),
     flex_shift_ms=[k['flex_due']-k['flex_old_due'] for k in fr],
     flex_due_after_accept_ms=[k['flex_due']-k['t'] for k in fr],
     flex_iterations=[k['flex_iterations'] for k in fr],
     flex_final_due_after_accept_ms=[k['due']-k['t'] for k in fr],
     flex_refusal_causes=dict(self.mrf_refusals),
     flex_refused_where_mr_rule_would_admit=self.mrf_refused_mr_would_admit)
  if self.mf:x['mf']=self.mf_counters(accepted)
  if self.mk:x['mk']=self.mk_counters(accepted)
  return x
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
    if self.mrl:x['due_accepted']=x['due']
    if self.busy[u] or self.pending[u]:rc=8;self.install_source[x['id']]='executor_'+('busy_and_pending' if self.busy[u] and self.pending[u] else 'busy' if self.busy[u] else 'pending')
    else:
     rc=self.c('install',u,x['id'],self.t,x['due']);self.install_source[x['id']]='core_rc'+str(rc)
     if rc==8:self.core_rc8_failed_on_ue[x['id']]=any(self.c('phase',u,kk['id'])==4 for kk in self.keys.values() if kk['u']==u and kk['id']!=x['id'])
    x['accept_rc']=rc;x['accepted']=rc==0
    if not rc:self.pending[u]=x;self.push(x['due']+x['jitter'],1,'timer',x)
   elif kind in ('request','retry'):
    if kind=='request':self.reqs[x['id']]=x
    self.try_request(x)
   elif kind=='timer':
    if self.mk and x.get('mk_gen') and self.t!=x['due']+x['jitter']:self.mkstat['stale_timer']+=1
    elif self.mrl:self.mr_timer(x)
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
    u=x['u']
    if self.rk_diag:rk0=(self.c('phase',u,x['op']) if x['key'] else self.c('ord_state',u,x['op']),self.c('rk_resume_count'),self.c('broken'))
    rc=self.c('release' if x['key'] else 'ord_release',u,x['op'],self.t)
    if self.rk_diag:self.release_diag.append(dict(t=self.t,u=u,op=x['op'],kind=x['kind'],key=x['key'],hold_ms=self.t-x['start'],state_before=rk0[0],broken_before=rk0[2],rc=rc,reopened=self.c('rk_resume_count')>rk0[1]))
    x['release_rc']=rc;self.busy[u]=False
    if x['key']:self.pending[u]=None
    if self.mf and x.get('mf_key') is not None:self.mf_release(x)
    if self.mrl and x.get('mr_relocation_key') is not None:self.mr_requalify(x)
    # Requests are reconsidered only on their existing fixed retry ticks.
   self.peak=max(self.peak,self.c('inflight',self.t))
   if self.c('broken') and self.first_broken is None:self.first_broken=self.t
   if self.rk_diag:
    b=bool(self.c('broken'))
    if b and not self.rk_stopped:self.stop_intervals.append([self.t,None])
    elif self.rk_stopped and not b:self.stop_intervals[-1][1]=self.t
    self.rk_stopped=b
  keys=list(self.keys.values());reqs=list(self.reqs.values());accepted=[k for k in keys if k['accepted']]
  served=[r for r in reqs if r.get('satisfied') is not None];unshared=[k for k in accepted if k.get('carrier')=='samecell']
  confirmed=[k for k in accepted if k.get('confirmed',10**20)<=k['t']+self.D]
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
   observed_late_key=sum(k.get('q_observed',-1)>k['t']+self.D for k in accepted),accepted_without_timely=len(accepted)-len(confirmed),
   offered_keys_after_broken=sum(self.first_broken is not None and k['t']>=self.first_broken for k in keys),
   key_confirm_rc=dict(collections.Counter(k.get('confirm_rc','no_confirmation') for k in accepted)),
   key_on_time_despite_service_over_500=sum(p['key'] is not None and p['q']-p['start']>500 and self.keys[p['key']].get('confirmed',10**20)<=self.keys[p['key']]['t']+self.D for p in self.proc))
  self.extra=self.mr_extra(accepted)   # pure queries; not part of the held-out summary
  if self.rk_diag:
   fails=[k for k in accepted if self.c('phase',k['u'],k['id'])==4]
   self.rk=dict(resume_count=self.c('rk_resume_count'),last_resume=self.c('rk_last_resume'),
    broken_at_end=bool(self.c('broken')),capacity_stop_only_at_end=self.c('rk_capacity_stop_only'),
    resume_enabled=self.c('rk_resume_enabled'),isolation=self.c('rk_isolation'),cap_k=self.c('rk_cap_k'),cap_c=self.c('rk_cap_c'),
    failed_records_at_end=self.c('rk_failed_records'),quarantined_at_end=self.c('rk_quarantined'),holders_at_end=self.c('rk_holders'),
    failed_tasks_authorized=sum('authorized' in k for k in fails),failed_tasks_never_authorized=sum('authorized' not in k for k in fails),
    ues_with_failed_task_at_end=len({k['u'] for k in fails}),stop_intervals=self.stop_intervals,core_refusals=dict(self.core_refusals))
   mrfc=['mrf_replacement_refused_rc5','mrf_replacement_refused_rc8','mrf_movement_refused_rc5','mrf_movement_refused_rc8']
   union=lambda labels:len(set().union(*[self.rk_req[x] for x in labels if x in self.rk_req]))
   self.rk.update(core_refusal_requests={x:len(v) for x,v in sorted(self.rk_req.items())},
    capacity_refusal_requests=union(['ride_rc5','ride_rc8','booking_rc5','booking_rc8_holders']+mrfc),
    r1_relevant_requests=union(['ride_rc5','ride_rc8','relocation_rc5','relocation_rc8']+mrfc))
  L.model_free(self.m);return self
