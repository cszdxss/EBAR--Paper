def rng(seed,i,purpose):return random.Random(int(hashlib.sha256(f'{seed}:{i}:{purpose}'.encode()).hexdigest()[:16],16))
def service(seed,i,purpose,sc,tail):
 r=rng(seed,i,purpose);p=r.random();ordinary=r.randrange(100,301) if sc else r.randrange(180,401)
 if tail and p<.03:return r.randrange(900,1101)
 if tail and p<.13:return r.randrange(600,701)
 return ordinary
def gen(seed,cfg):
 keys=[];reqs=[]
 for i in range(60):
  r=rng(seed,i,'key');t=100+i*600+r.randrange(30);u=i%6+1
  keys.append(dict(id=i+1,t=t,u=u,sc_service=service(seed,i,'sc_service',True,cfg['tail']),tail=r.randrange(20,81),jitter=r.randrange(11)))
  r=rng(seed,i,'associated_request')
  if r.random()<cfg['prob']:
   at=t+r.randrange(cfg['lo'],cfg['hi']+1);reqs.append(dict(id=i*2+1,t=at,u=u,target=r.choice(['B','C']),expires=at+2400,eligible=r.random()<.85,f1_service=service(seed,i,'associated_service',False,cfg['tail']),tail=r.randrange(20,81),origin_key=i+1))
  r=rng(seed,i,'background_request')
  if cfg['name']!='no_opportunity' and r.random()<.3:
   at=t+r.randrange(600);reqs.append(dict(id=i*2+2,t=at,u=r.randrange(1,7),target=r.choice(['A','B','C']),expires=at+2400,eligible=True,f1_service=service(seed,i,'background_service',False,cfg['tail']),tail=r.randrange(20,81),origin_key=None))
 return dict(seed=seed,config=cfg,C_start=cfg['C'],keys=keys,requests=reqs)
