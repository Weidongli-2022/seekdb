# -*- coding: utf-8 -*-
"""学习报告 Markdown 结构校验：表格列数一致性、代码围栏配对、图片引用存在性、链接格式。"""
import os
import re

F = r'D:\2026-OB决赛备赛\learning-report\README.md'
BASE = os.path.dirname(F)
lines = open(F, encoding='utf-8').read().split('\n')

problems = []

# 1) 代码围栏配对
fences = [i for i, l in enumerate(lines) if l.strip().startswith('```')]
if len(fences) % 2:
    problems.append('代码围栏数为奇数，未成对闭合：%d' % len(fences))

# 2) 表格列数一致性（按连续表块判定）
in_code = False
tbl = []


def flush(tbl):
    if len(tbl) < 2:
        return
    counts = [t[2] for t in tbl]
    base = counts[0]
    for (ln, txt, c) in tbl:
        if c != base:
            problems.append('表格列数不一致：第 %d 行 %d 列，表头 %d 列 -> %s' % (ln, c, base, txt[:60]))
    # 分隔行必须是第二行
    if not re.match(r'^\s*\|?[\s:\-\|]+\|?\s*$', tbl[1][1]):
        problems.append('表格第 %d 行缺少合法分隔行：%s' % (tbl[1][0], tbl[1][1][:60]))


for i, l in enumerate(lines, 1):
    if l.strip().startswith('```'):
        in_code = not in_code
        continue
    if in_code:
        continue
    if l.strip().startswith('|') and l.strip().endswith('|'):
        # 统计未转义的竖线
        c = len(re.findall(r'(?<!\\)\|', l)) - 1
        tbl.append((i, l, c))
    else:
        flush(tbl)
        tbl = []
flush(tbl)

# 3) 图片引用存在
for i, l in enumerate(lines, 1):
    for m in re.finditer(r'!\[([^\]]*)\]\(([^)]+)\)', l):
        p = os.path.join(BASE, m.group(2).replace('/', os.sep))
        if not os.path.exists(p):
            problems.append('图片缺失：第 %d 行 -> %s' % (i, m.group(2)))

# 4) 链接格式（http 链接必须是 http/https，代码块内除外）
in_code = False
for i, l in enumerate(lines, 1):
    if l.strip().startswith('```'):
        in_code = not in_code
        continue
    if in_code:
        continue
    for m in re.finditer(r'\]\(([^)]+)\)', l):
        u = m.group(1).strip()
        if u.startswith('http') and not u.startswith(('http://', 'https://')):
            problems.append('链接协议异常：第 %d 行 -> %s' % (i, u[:60]))

# 5) 标题层级连续性（跳过代码块内的 # 注释）
prev = 0
in_code = False
for i, l in enumerate(lines, 1):
    if l.strip().startswith('```'):
        in_code = not in_code
        continue
    if in_code:
        continue
    m = re.match(r'^(#{1,6})\s', l)
    if m:
        lvl = len(m.group(1))
        if prev and lvl > prev + 1:
            problems.append('标题层级跳跃：第 %d 行 h%d（上一个 h%d）' % (i, lvl, prev))
        prev = lvl

print('总行数: %d   字符数: %d' % (len(lines), len('\n'.join(lines))))
print('代码块: %d   表格块: %d   图片: %d   标题: %d'
      % (len(fences) // 2,
         sum(1 for i, l in enumerate(lines) if re.match(r'^\s*\|[\s:\-\|]+\|\s*$', l)),
         len(re.findall(r'!\[', '\n'.join(lines))),
         sum(1 for l in lines if re.match(r'^#{1,6}\s', l))))
if problems:
    print('\n发现 %d 处问题：' % len(problems))
    for p in problems:
        print('  -', p)
else:
    print('\n✅ 结构校验通过：表格列数一致、围栏成对、图片齐全、链接协议正确、标题层级连续')
