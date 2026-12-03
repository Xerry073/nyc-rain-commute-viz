import re

t = open('paper/paper.md', encoding='utf-8').read()
body = t.split('## 图表清单与状态')[0]
secs = re.split(r'\n(?=#)', body)
total = 0
for s in secs:
    head = s.split('\n')[0][:46]
    n = len(re.findall(r'[\u4e00-\u9fff]', s))
    total += n
    print(f'{n:6d}  {head}')
print(f'TOTAL  {total}')
