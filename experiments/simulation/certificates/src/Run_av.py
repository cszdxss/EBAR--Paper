# Executor of the simulation of release certificates.
#
# Based on ../synthetic/reopening_k/scripts/Run_rk.py.  With av=None it runs the held-out
# executor's path, statement for statement, except that
#   * the context id passed to the core is self.ctx[u] (== u unless a study run renews it),
#   * the account is self.ms[a] with a == 0 (one account unless a study run uses one per DU),
#   * arrays are sized by trace['N'] (6 for the stored traces).
# src/selfcheck.py runs that path against the stored records.  Study mode (av = dict(...)) adds
#   * N UEs on 3 cells A/B/C = DUs 0/1/2 under one CU, with per-procedure faults F-a to F-d
#     drawn from the trace's pre-drawn 'fz' values;
#   * a ground-truth ledger of DU contexts, driven by the simulated DU's release events
#     (never read by a policy);
#   * the give-back policies P0, P0d, P1(T), P2, P3, P3d, P4(T_lease);
#   * watchdog events ('wd') at every instant a watchdog decision can change
#     (authorized+L, booking end, key endpoint+1, due+J+1).
MR_ENVELOPE=800   # EBAR_ORD_ENVELOPE / bridge model_book envelope (ms)
CELL={'A':0,'B':1,'C':2};CELLS='ABC'
INF=float('inf')
L_OCC=800         # bridge occupancy L and ordinary envelope (ms)
J_TASK=20         # bridge task jitter J (ms)
class Run:
 def __init__(self,trace,mode,due,cap,guard=None,flex=True,d_ms=3100,breq_ms=500,rk_diag=True,av=None):
  self.trace=trace;self.mode=mode;self.due=due;self.cap=cap;self.av=av
  NU=int(trace.get('N',6));self.NU=NU
  if av is None:
   self.m=L.model_new(cap,trace["C_start"]) if guard is None else L.model_new_g(cap,trace["C_start"],guard)
   self.ms=[self.m]
  else:
   self.ms=[L.model_new(cap,trace["C_start"]) for _ in range(3 if av['per_du'] else 1)]
   for m in self.ms:L.model_av_set_retire(m,1 if av['retire'] else 0)
   self.m=self.ms[0]
  self.events=[];self.seq=0;self.t=0;self.keys={};self.reqs={};self.pending=[None]*(NU+1);self.pos=['A']*(NU+1);self.busy=[False]*(NU+1)
  self.ctx=list(range(NU+1))
  self.rows=[];self.proc=[];self.ord=1000000;self.peak=0;self.key_failures=[];self.first_broken=None;self.watchdog_results=[]
  self.flex=bool(flex);self.mrl=mode in ('MR','MRF')
  self.reloc_reasons=collections.Counter();self.mrf_refusals=collections.Counter();self.mrf_refused_mr_would_admit=0
  self.D=int(d_ms);self.BREQ=int(breq_ms);self.install_source={};self.core_rc8_failed_on_ue={}
  self.rk_diag=bool(rk_diag);self.core_refusals=collections.Counter();self.release_diag=[];self.stop_intervals=[];self.rk_stopped=False;self.rk={}
  self.rk_req=collections.defaultdict(set)
  if av is not None:self.av_init()
  for k in trace['keys']:self.push(k['t'],2,'key',dict(k))
  for r in trace['requests']:self.push(r['t'],3,'request',dict(r))
 def push(self,t,pri,kind,data):
  if self.av is not None and t>self.av['t_end']:return
  self.seq+=1;heapq.heappush(self.events,(t,pri,self.seq,kind,data))
 def c(self,name,*args):return getattr(L,'model_'+name)(self.m,*args)
 def ca(self,a,name,*args):return getattr(L,'model_'+name)(self.ms[a],*args)
 def satisfy(self,u):
  for r in self.reqs.values():
   if r['u']==u and r.get('satisfied') is None and r['t']<=self.t<=r['expires'] and self.pos[u]==r['target']:
    r['satisfied']=self.t;r['at_arrival']=self.t==r['t'];r['actual_target']=self.pos[u]
 def acct_k(self,k):return k.get('acct',0)
 def acct_r(self,r):return CELL[r['target']] if (self.av is not None and self.av['per_du']) else 0
 def start(self,k,r):
  u=k['u'] if k else r['u'];ride=bool(k and r)
  if self.av is not None:
   grc=self.av_gate(k,r,u)
   if grc:return grc
  if k:
   rc=self.ca(self.acct_k(k),'authorize',k.get('ctx',u),k['id'],self.t,int(ride))
  else:
   self.ord+=1;rc=self.ca(self.acct_r(r),'book',self.ctx[u],self.ord,self.t)
  if rc and self.rk_diag:self.rk_refusal('ride' if ride else 'fallback' if k else 'booking',u,rc,r['id'] if r else None)
  if rc:
   if self.av is not None:self.av_refusal(k,r,u,rc)
   return rc
  # These are pre-drawn environment outcomes, never supplied to the policy.
  service=r['f1_service'] if r else k['sc_service'];tail=r['tail'] if r else k['tail']
  p=dict(u=u,op=k['id'] if k else self.ord,key=k['id'] if k else None,request=r['id'] if r else None,
         kind='ride' if ride else 'ordinary' if r else 'samecell',start=self.t,q=self.t+service,z=self.t+service+tail,
         source=self.pos[u],target=r['target'] if r else self.pos[u])
  self.proc.append(p);self.busy[u]=True
  if k:k.update(authorized=self.t,carrier=p['kind'])
  if self.av is not None:self.av_dispatch(p,k,r)
  else:self.push(p['q'],0,'confirm',p);self.push(p['z'],0,'release',p)
  return 0
 def rk_refusal(self,kind,u,rc,rid=None):
  sub=''
  if rc==8 and kind=='booking':
   sub='_failed_on_ue' if any(kk['u']==u and kk.get('accepted') and self.c('phase',u,kk['id'])==4 for kk in self.keys.values()) else '_holders'
  self.core_refusals[kind+'_rc'+str(rc)+sub]+=1
  if rid is not None:self.rk_req_add(kind+'_rc'+str(rc)+sub,rid)
 def rk_req_add(self,label,rid):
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
  elif k and self.ca(self.acct_k(k),'phase',k.get('ctx',u),k['id'])==1:
   if self.mrl:reason=self.mrf_relocate(k,r) if self.mode=='MRF' and self.flex else self.mr_relocate(k,r)
   elif self.mode=='WC' and r['eligible']:
    rc=self.start(k,r);reason=None if rc==0 else 'ride_core_'+str(rc)
    r['ride_attempts']=r.get('ride_attempts',0)+1
    if rc:r['ride_refusals']=r.get('ride_refusals',0)+1
   else:reason='source_protection' if self.mode!='WC' else 'ride_ineligible'
  else:
   rc=self.start(None,r);reason=None if rc==0 else 'ordinary_core_'+str(rc)
  r['attempts']=r.get('attempts',0)+1
  if reason:
   r['refusals']=r.get('refusals',0)+1;r['last_refusal']=reason
   if self.av is not None:r.setdefault('reasons',collections.Counter())[reason]+=1
   if self.t+100<=r['expires']:self.push(self.t+100,4,'retry',r)
  else:r['dispatched']=self.t
 # ---------------- MR (move-first) additions; reached only in modes MR / MRF (unchanged) ----------------
 def mr_relocate(self,k,r):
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
  u=r['u']
  service=r['f1_service'];tail=r['tail']
  p=dict(u=u,op=op,key=None,request=r['id'],kind='ordinary',start=self.t,q=self.t+service,z=self.t+service+tail,
         source=self.pos[u],target=r['target'])
  self.proc.append(p);self.busy[u]=True
  self.push(p['q'],0,'confirm',p);self.push(p['z'],0,'release',p)
 def mr_timer(self,x):
  if self.t!=x['due']+x['jitter']:x.setdefault('mr_stale_timers',[]).append(self.t);return
  if self.c('phase',x['u'],x['id'])!=1:return
  if self.busy[x['u']]:x.setdefault('mr_fallback_blocked',[]).append(self.t);return
  rc=self.start(x,None)
  if rc:self.key_failures.append(dict(id=x['id'],at=self.t,rc=rc))
 def mr_requalify(self,p):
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
  return x
 def execute(self):
  av=self.av
  while self.events:
   self.t,_,_,kind,x=heapq.heappop(self.events)
   if av is None:
    wrc=self.c('watchdog',self.t)
    if wrc:self.watchdog_results.append(dict(t=self.t,rc=wrc,kind=kind))
   else:
    self.av_advance(self.t)
    for a in range(len(self.ms)):self.ca(a,'watchdog',self.t)
   if kind=='key':
    self.keys[x['id']]=x;u=x['u'];x['due']=self.t+self.due
    if self.mrl:x['due_accepted']=x['due']
    if self.busy[u] or self.pending[u]:rc=8;self.install_source[x['id']]='executor_'+('busy_and_pending' if self.busy[u] and self.pending[u] else 'busy' if self.busy[u] else 'pending')
    elif av is not None and self.unavail[u]:rc=8;self.install_source[x['id']]='executor_ue_unavailable'
    else:
     if av is not None:x['acct']=CELL[self.pos[u]] if av['per_du'] else 0;x['ctx']=self.ctx[u]
     rc=self.ca(self.acct_k(x),'install',x.get('ctx',u),x['id'],self.t,x['due']);self.install_source[x['id']]='core_rc'+str(rc)
     if rc==8 and av is None:self.core_rc8_failed_on_ue[x['id']]=any(self.c('phase',u,kk['id'])==4 for kk in self.keys.values() if kk['u']==u and kk['id']!=x['id'])
    x['accept_rc']=rc;x['accepted']=rc==0
    if not rc:
     self.pending[u]=x;self.push(x['due']+x['jitter'],1,'timer',x)
     if av is not None:self.push(x['due']+J_TASK+1,5,'wd',None);self.push(x['t']+self.D+1,5,'wd',None)
   elif kind in ('request','retry'):
    if kind=='request':self.reqs[x['id']]=x
    self.try_request(x)
   elif kind=='timer':
    if self.mrl:self.mr_timer(x)
    elif self.ca(self.acct_k(x),'phase',x.get('ctx',x['u']),x['id'])==1:
     rc=self.start(x,None)
     if rc:self.key_failures.append(dict(id=x['id'],at=self.t,rc=rc))
   elif kind=='confirm':
    u=x['u']
    if av is not None and x.get('no_confirm'):pass
    else:
     if not x.get('detached'):self.pos[u]=x['target'];self.satisfy(u)
     if av is not None:x['confirmed_at']=self.t
     if x['key']:
      rc=self.ca(x.get('acct',0),'confirm',x.get('ctx',u),x['op'],self.t)
      k=self.keys[x['key']];k['q_observed']=self.t;k['confirm_rc']=rc
      if self.ca(x.get('acct',0),'confirmed',x.get('ctx',u),x['op']):k['confirmed']=self.t
   elif kind=='release':
    u=x['u']
    if av is not None:self.av_original_release(x)
    else:
     if self.rk_diag:rk0=(self.c('phase',u,x['op']) if x['key'] else self.c('ord_state',u,x['op']),self.c('rk_resume_count'),self.c('broken'))
     rc=self.c('release' if x['key'] else 'ord_release',u,x['op'],self.t)
     if self.rk_diag:self.release_diag.append(dict(t=self.t,u=u,op=x['op'],kind=x['kind'],key=x['key'],hold_ms=self.t-x['start'],state_before=rk0[0],broken_before=rk0[2],rc=rc,reopened=self.c('rk_resume_count')>rk0[1]))
     x['release_rc']=rc;self.busy[u]=False
     if x['key']:self.pending[u]=None
     if self.mrl and x.get('mr_relocation_key') is not None:self.mr_requalify(x)
    # Requests are reconsidered only on their existing fixed retry ticks.
   elif av is not None:self.av_event(kind,x)
   if av is None:
    self.peak=max(self.peak,self.c('inflight',self.t))
    if self.c('broken') and self.first_broken is None:self.first_broken=self.t
    if self.rk_diag:
     b=bool(self.c('broken'))
     if b and not self.rk_stopped:self.stop_intervals.append([self.t,None])
     elif self.rk_stopped and not b:self.stop_intervals[-1][1]=self.t
     self.rk_stopped=b
   else:self.av_after_event()
  if av is not None:
   self.av_finish();return self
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
  self.extra=self.mr_extra(accepted)   # pure queries; not part of the recorded summary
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

 # =====================================================================================
 # STUDY MODE (av is not None).  Nothing below runs in the self-check path.
 # =====================================================================================
 def av_init(self):
  av=self.av;NU=self.NU
  self.du_up=[True,True,True];self.unavail=[False]*(NU+1)
  self.next_ctx=100000
  self.watch=[]            # dispatched procedures not yet judged by the core (failure detection)
  self.claims=[]           # dispatched procedures whose core claim is still open
  self.live=[]             # procedures whose DU context is live (ground-truth ledger)
  self.live_n=0;self.live_du=[0,0,0];self.live_peak=0;self.live_peak_du=[0,0,0]
  self.above_k_ms=0;self.above_k_du_ms=0;self.live_now_above=False;self.live_du_above=False
  self.last_t=0;self.blocked_ms=0.0;self.stop_ms=0.0;self.blocked_now=0.0;self.stop_now=0.0
  self.records_peak=0;self.ords_peak=0
  self.involved=set();self.drops=[];self.givebacks=[];self.failed=[];self.anomalies=collections.Counter()
  self.cost_ue_ctx=0;self.cost_lease_cut_healthy=0;self.refusals=collections.Counter();self.cmd_sent=0
  self.fault_count=collections.Counter()
 def rnd(self,*parts):
  h=hashlib.sha256(':'.join(str(x) for x in (self.trace['seed'],)+parts).encode()).hexdigest()
  return random.Random(int(h[:16],16))
 def fault_kind(self,fz):
  av=self.av
  if fz['uf']>=av['p']:return None
  acc=0.0
  for kind,w in av['mix']:
   acc+=w
   if fz['kind_u']<acc:return kind
  return av['mix'][-1][0]
 def av_gate(self,k,r,u):
  """Executor-side refusals before the core is asked: the UE is reselecting after a DU loss,
  or the procedure involves a DU whose F1 association is down (the CU cannot reach it)."""
  if self.unavail[u]:self.refusals['exec_ue_unavailable']+=1;return -3
  tgt=CELL[r['target']] if r else CELL[self.pos[u]];src=CELL[self.pos[u]]
  if not self.du_up[tgt] or not self.du_up[src]:self.refusals['exec_du_down']+=1;return -2
  return 0
 def av_refusal(self,k,r,u,rc):
  a=self.acct_k(k) if k else self.acct_r(r)
  if rc==8 and self.ca(a,'rk_holders')<self.cap:lab='lockout_rc8'
  elif rc in (5,8):lab='capacity_rc'+str(rc)
  elif rc==10:lab='stopped_rc10'
  else:lab='other_rc'+str(rc)
  self.refusals[('key_' if k else 'req_')+lab]+=1
 def set_rel(self,p,t):
  """Ground truth: the simulated DU releases this procedure's context at t (never if INF).
  Only moves the release earlier; the ledger is updated by the 'du_rel' event."""
  if t>=p['rel_t']:return
  p['rel_t']=t;p['rel_v']+=1
  if t<INF:self.push(int(t),-1,'du_rel',(p,p['rel_v']))
 def av_dispatch(self,p,k,r):
  av=self.av;it=r if (r and not k) else k;fz=it['fz'];u=p['u']
  kind=self.fault_kind(fz)
  p.update(du=CELL[p['target']],acct=self.acct_k(k) if k else self.acct_r(r),ctx=k.get('ctx',u) if k else self.ctx[u],
           fault=kind,fz=fz,rel_t=INF,rel_v=0,live=True,claim_open=True,detected=None,detached=False,retired=False,
           returned=None,return_trigger=None,t_fail=None,no_confirm=False,no_release=False,corr=False)
  self.live.append(p);self.live_n+=1;self.live_du[p['du']]+=1
  self.watch.append(p);self.claims.append(p)
  if kind:self.fault_count[kind]+=1;self.involved.add(u)
  if kind is None:
   self.push(p['q'],0,'confirm',p);self.push(p['z'],0,'release',p);self.set_rel(p,p['z'])
  elif kind=='a':      # F-a: UE never completes; DU keeps the context until a release command
   pass
  elif kind=='c':      # F-c: UE completes; DU releases after a long heavy-tailed delay and answers then
   zs=p['z']+fz['slow'];p['z_slow']=zs
   self.push(p['q'],0,'confirm',p);self.push(zs,0,'release',p);self.set_rel(p,zs)
  else:                # F-b / F-d: the DU's F1 association drops during the procedure
   td=p['start']+int(fz['drop_frac']*(p['q']-p['start']));p['t_drop']=td
   self.push(td,0,'du_drop',(p['du'],kind,fz['outage'],p))
  if av['lease'] is not None:
   T=av['lease']
   self.push(int(p['start']+T*(1+fz['lease_eps'])+fz['lease_delta']),-1,'lease_du',p)
   self.push(p['start']+T+av['lease_margin'],0,'lease_cu',p)
  self.push(p['start']+L_OCC,5,'wd',None)
 def held(self,p):
  if p['key'] is not None:return self.ca(p['acct'],'av_held',p['ctx'],p['op'])==1
  return self.ca(p['acct'],'ord_state',p['ctx'],p['op']) in (1,4)
 def close_claim(self,p,trigger):
  p['claim_open']=False;p['returned']=self.t;p['return_trigger']=trigger
  if p in self.claims:self.claims.remove(p)
 def give_back(self,p,trigger):
  """The policy returns the claim (core release on the claim's own identity).
  Unsafe if the ground-truth ledger still says the DU context is live."""
  if not p['claim_open']:return False
  if not self.held(p):self.close_claim(p,'core_settled');return False
  rc=self.ca(p['acct'],'release' if p['key'] is not None else 'ord_release',p['ctx'],p['op'],self.t)
  if self.held(p):self.anomalies['release_did_not_settle_rc'+str(rc)]+=1;return False
  self.close_claim(p,trigger)
  failed=p['detected'] is not None or bool(p['fault'])
  self.givebacks.append(dict(t=self.t,trigger=trigger,unsafe=p['live'],fault=p['fault'] or ('timing' if failed else None),
                             failed=failed,du=p['du'],rc=rc))
  if self.av['retire']:self.ctx_released(p)
  return True
 def ctx_released(self,p):
  """Mark the FAILED record's context released and collect it.  If the record is not FAILED yet
  (claim given back while RUNNING), this happens at detection."""
  if p['key'] is None or p.get('ctxrel_done'):return
  if self.ca(p['acct'],'phase',p['ctx'],p['op'])==4:
   self.ca(p['acct'],'av_ctx_released',p['ctx'],p['op'],self.t);p['ctxrel_done']=True
   self.ca(p['acct'],'av_collect',self.t)
  else:p['ctxrel_want']=True
 def av_original_release(self,x):
  """The DU's answer for the procedure's own context arrives (normal completion, or the slow
  DU's late answer).  Every policy accepts it; it is the only give-back trigger of P0."""
  u=x['u']
  if x['no_release']:return
  if x['claim_open'] and self.held(x) and (x['detected'] is not None or x['fault']):
   self.give_back(x,'original')
  else:
   was=x['claim_open'] and self.held(x)
   rc=self.ca(x['acct'],'release' if x['key'] is not None else 'ord_release',x['ctx'],x['op'],self.t)
   x['release_rc']=rc
   if was and not self.held(x):self.close_claim(x,'normal')
  if not x['detached']:
   self.busy[u]=False
   if x['key']:self.pending[u]=None
 def retire_ue(self,p):
  """Non-P0 policies at a failure: retire the UE context (cost: one UE context released) and
  send a UE Context Release Command toward the DU holding the procedure's context, when its
  association is up.  The DU answers (C-REL) once it has released the context: a responsive
  DU releases it after fz['cmd'] ms, a slow DU (F-c) only at its own late release."""
  if p['retired']:return
  p['retired']=True;self.cost_ue_ctx+=1
  if not self.du_up[p['du']]:return          # association down: the command cannot be sent
  self.cmd_sent+=1
  if not p['live']:ans=self.t+p['fz']['cmd']
  elif p['fault']=='c':ans=p['rel_t']
  else:ans=self.t+p['fz']['cmd'];self.set_rel(p,ans)
  if ans<INF:self.push(int(ans),0,'crel',p)
 def detach(self,p,t_back):
  """The UE leaves the failed procedure and is back (new context if retired) at t_back."""
  if p['detached']:return
  p['detached']=True;self.busy[p['u']]=True
  self.push(int(t_back),0,'ue_back',p)
 def on_detect(self,p):
  av=self.av;p['detected']=self.t
  p['t_fail']=min(self.t,p.get('t_drop_seen',INF))
  self.failed.append(p)
  if p['fault']:self.involved.add(p['u'])
  if av['retire']:
   if p.get('ctxrel_want'):self.ctx_released(p)
   self.retire_ue(p)
   if av['timer'] is not None and p['claim_open']:self.push(self.t+av['timer'],0,'pol_timer',p)
  if p['fault'] or av['retire']:self.detach(p,self.t+p['fz']['reaccess'])
 def pick_live(self,u,pref):
  if self.du_up[pref]:return CELLS[pref]
  live=[d for d in range(3) if self.du_up[d]]
  if not live:return CELLS[pref]
  return CELLS[self.rnd('pick',u,self.t).choice(live)]
 def av_event(self,kind,x):
  av=self.av
  if kind=='wd':return
  if kind=='du_rel':
   p,v=x
   if v==p['rel_v'] and p['live']:
    p['live']=False;self.live_n-=1;self.live_du[p['du']]-=1;self.live.remove(p)
    if av.get('oracle') and p['claim_open'] and (p['fault'] or p['detected'] is not None):self.give_back(p,'oracle')
   return
  if kind=='crel':
   if av['retire']:self.give_back(x,'crel')
   return
  if kind=='pol_timer':self.give_back(x,'timer');return
  if kind=='lease_du':          # P4: the DU itself drops a context still live at lease expiry
   if x['live']:
    if x['detected'] is None and not x['fault']:self.cost_lease_cut_healthy+=1
    self.set_rel(x,self.t);self.av_event('du_rel',(x,x['rel_v']))
   return
  if kind=='lease_cu':self.give_back(x,'lease');return
  if kind=='ue_back':
   p=x;u=p['u']
   self.busy[u]=False
   if p['key'] is not None and self.pending[u] is not None and self.pending[u]['id']==p['key']:self.pending[u]=None
   if av['retire']:self.next_ctx+=1;self.ctx[u]=self.next_ctx
   pref=CELL[p['target']] if p.get('confirmed_at') is not None else CELL[p['source']]
   self.pos[u]=self.pick_live(u,pref)
   return
  if kind=='reselect':
   u=x;self.unavail[u]=False;self.pos[u]=self.pick_live(u,CELL[self.pos[u]]);return
  if kind=='du_drop':
   du,fk,outage,src=x
   if not self.du_up[du]:return      # already down: the procedure was caught by that drop
   self.du_up[du]=False;resetup=self.t+outage if fk=='b' else INF
   self.drops.append(dict(t=self.t,du=du,kind=fk,outage=outage if fk=='b' else None))
   for p in list(self.live):
    if p['du']!=du:continue
    p['t_drop_seen']=self.t;self.involved.add(p['u'])
    if p is src:
     self.set_rel(p,resetup)          # F-b: released when the DU re-initialises; F-d: never
    else:                              # other procedures toward the same DU lose their evidence
     p['corr']=True
     if not p['fault']:p['fault']='drop_corr'
     if p['q']>self.t and p.get('confirmed_at') is None:p['no_confirm']=True
     if p['rel_t']>self.t:p['no_release']=True
     if fk=='b':self.set_rel(p,min(p['rel_t'],resetup))
   if av['assoc_release']:     # P2: give back every claim toward the DU, retire those UEs
    for p in list(self.claims):
     if p['du']==du:
      self.give_back(p,'assoc_drop')
      if not p['retired']:p['retired']=True;self.cost_ue_ctx+=1
      if p['detected'] is None:p['detected_early']=self.t
      self.detach(p,self.t+p['fz']['reaccess'])
   for u in range(1,self.NU+1):
    if self.pos[u]==CELLS[du] and not self.busy[u]:
     self.unavail[u]=True;self.involved.add(u)
     self.push(self.t+self.rnd('reselect',u,self.t).randrange(100,501),0,'reselect',u)
   if resetup<INF:self.push(int(resetup),0,'du_setup',du)
   return
  if kind=='du_setup':
   du=x;self.du_up[du]=True
   if av['epoch']:             # P3/P3d: F1 Setup of the same gNB-DU on a new association
    for p in list(self.claims):
     if p['du']==du and p['start']<self.t:self.give_back(p,'epoch')
   return
  raise ValueError(kind)
 def av_advance(self,t):
  """Integrate the time-weighted states over [last_t, t)."""
  dt=t-self.last_t
  if dt>0:
   self.blocked_ms+=dt*self.blocked_now;self.stop_ms+=dt*self.stop_now
   if self.live_now_above:self.above_k_ms+=dt
   if self.live_du_above:self.above_k_du_ms+=dt
   self.last_t=t
 def av_after_event(self):
  # failure detection: the core's own decision (task FAILED / booking TIMEOUT)
  for p in list(self.watch):
   if p['key'] is not None:
    ph=self.ca(p['acct'],'phase',p['ctx'],p['op'])
    if ph==4:self.on_detect(p);self.watch.remove(p)
    elif ph in (3,-1):self.watch.remove(p)
   else:
    st=self.ca(p['acct'],'ord_state',p['ctx'],p['op'])
    if st==4:self.on_detect(p);self.watch.remove(p)
    elif st in (2,3,-1):self.watch.remove(p)
  # account state (time-weighted until the next event)
  n=len(self.ms);bl=0;st=0;rec=0;orc=0;inf=0
  for a in range(n):
   b=self.ca(a,'broken');h=self.ca(a,'rk_holders')
   if b:st+=1
   if b or h>=self.cap:bl+=1
   rec+=self.ca(a,'av_count');orc+=self.ca(a,'av_ord_count');inf+=self.ca(a,'inflight',self.t)
  self.blocked_now=bl/n;self.stop_now=st/n
  self.records_peak=max(self.records_peak,rec);self.ords_peak=max(self.ords_peak,orc)
  self.peak=max(self.peak,inf)
  if st and self.first_broken is None:self.first_broken=self.t
  self.live_peak=max(self.live_peak,self.live_n)
  for d in range(3):self.live_peak_du[d]=max(self.live_peak_du[d],self.live_du[d])
  self.live_now_above=self.live_n>self.cap;self.live_du_above=max(self.live_du)>self.cap
 def av_finish(self):
  av=self.av;T=av['t_end'];self.av_advance(T)
  keys=list(self.keys.values());reqs=list(self.reqs.values())
  def kstat(ks):
   return dict(offered=len(ks),accepted=sum(bool(k.get('accepted')) for k in ks),
               admitted=sum('authorized' in k for k in ks),
               on_time=sum(k.get('confirmed',10**20)<=k['t']+self.D for k in ks))
  def rstat(rs):
   adm=sum((r.get('dispatched') is not None) or (r.get('satisfied') is not None) for r in rs)
   return dict(offered=len(rs),admitted=adm,refused=len(rs)-adm,dispatched=sum(r.get('dispatched') is not None for r in rs),
               served=sum(r.get('satisfied') is not None for r in rs),refusal_attempts=sum(r.get('refusals',0) for r in rs))
  clean=lambda u:u not in self.involved
  reasons=collections.Counter()
  for r in reqs:
   if r.get('dispatched') is None and r.get('satisfied') is None:reasons[r.get('last_refusal','none')]+=1
  # failed procedures and the time until their claim was given back (censored at t_end)
  fl=[]
  for p in self.proc:
   if p.get('detected') is None and p.get('detected_early') is None:continue
   tf=p['t_fail'] if p.get('t_fail') is not None else p['detected_early']
   ret=p['returned']
   held_at_fail=ret is None or ret>=tf
   fl.append(dict(fault=p['fault'] or 'timing',t_fail=tf,returned=ret,trigger=p['return_trigger'],held=held_at_fail))
  hf=[f for f in fl if f['held']]
  ret_ms=[f['returned']-f['t_fail'] for f in hf if f['returned'] is not None]
  cens=[(f['returned'] if f['returned'] is not None else T)-f['t_fail'] for f in hf]
  gb=[g for g in self.givebacks if g['failed']]
  n=len(self.ms)
  rec=sum(self.ca(a,'av_count') for a in range(n));orc=sum(self.ca(a,'av_ord_count') for a in range(n))
  self.result=dict(
   keys_all=kstat(keys),keys_clean=kstat([k for k in keys if clean(k['u'])]),
   reqs_all=rstat(reqs),reqs_clean=rstat([r for r in reqs if clean(r['u'])]),
   ues=self.NU,ues_involved=len(self.involved),
   refused_req_last_reason=dict(reasons),refusal_attempts_by_kind=dict(self.refusals),
   blocked_frac=self.blocked_ms/T,stopped_frac=self.stop_ms/T,
   failures=len(fl),failures_held=len(hf),returned=len(ret_ms),never_returned=len(hf)-len(ret_ms),
   ret_ms=sorted(ret_ms),ret_mean_censored_ms=(sum(cens)/len(cens)) if cens else None,
   failures_by_fault=dict(collections.Counter(f['fault'] for f in hf)),
   never_returned_by_fault=dict(collections.Counter(f['fault'] for f in hf if f['returned'] is None)),
   givebacks_failed=len(gb),unsafe=sum(g['unsafe'] for g in gb),
   unsafe_by_fault=dict(collections.Counter(g['fault'] for g in gb if g['unsafe'])),
   unsafe_by_trigger=dict(collections.Counter(g['trigger'] for g in gb if g['unsafe'])),
   givebacks_by_trigger=dict(collections.Counter(g['trigger'] for g in gb)),
   live_peak=self.live_peak,live_peak_du=max(self.live_peak_du),above_k_ms=self.above_k_ms,above_k_du_ms=self.above_k_du_ms,
   inflight_peak_core=self.peak,
   records_end=rec,records_peak=self.records_peak,ords_end=orc,ords_peak=self.ords_peak,
   failed_records_end=sum(self.ca(a,'av_failed_any') for a in range(n)),
   cost_ue_ctx=self.cost_ue_ctx,cost_lease_cut_healthy=self.cost_lease_cut_healthy,cmd_sent=self.cmd_sent,
   faults_injected=dict(self.fault_count),drops=len(self.drops),drops_b=sum(d['kind']=='b' for d in self.drops),
   drops_d=sum(d['kind']=='d' for d in self.drops),du_down_at_end=sum(not x for x in self.du_up),
   dispatched=len(self.proc),anomalies=dict(self.anomalies),
   stopped_at_end=sum(self.ca(a,'broken') for a in range(n)),
   resumes=sum(self.ca(a,'rk_resume_count') for a in range(n)))
  for m in self.ms:L.model_free(m)
