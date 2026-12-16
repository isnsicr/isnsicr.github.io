import json,pandas as pd,numpy as np
from pathlib import Path
m=pd.read_csv('v14_teacher_mapping.csv')
a=pd.read_csv('v14_teacher_mapping_audit.csv')
# Individual choices among documented regional references. Leave distinct peaks without a reliable candidate unmatched.
choices={51:1123,59:67857,61:2688,126:292,134:116,179:100617,210:404,234:257,245:138,257:140,330:6434,341:98120,350:2888,369:3704,370:924,378:83134,460:28901,467:2995,468:139,473:144,478:4034,480:4685,497:1939}
for n,i in choices.items():
 assert ((a.number==n)&(a.id==i)).any()
 if i not in m.id.values:m.loc[m.number==n,['id','status']]=[i,'representative']
assert m.id.dropna().is_unique and len(m)==501
m.to_csv('adopted_mapping.csv',index=False)
truth=json.load(open('v14_teacher_hierarchy.json'))
T=list(map(set,truth['T']))
T[3]=set(m.id.dropna().astype(int))
S=[set.union(*T[:i]) for i in range(1,6)]
truth.update(policy='provisional-identities',items=501,unassigned=int(m.id.isna().sum()),T=list(map(sorted,T)),S=list(map(sorted,S)))
Path('adopted.json').write_text(json.dumps(truth))
print(m.status.value_counts(),list(map(len,S)))
