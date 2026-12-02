# -*- coding: utf-8 -*-
"""交付物结构校验：索引 HTML 标签配对 + 迭代记录 Markdown 结构。"""
import re

H = r'D:\2026-OB决赛备赛\备赛资料索引.html'
L = r'D:\2026-OB决赛备赛\学习报告-自评审与十轮迭代记录.md'

h = open(H, encoding='utf-8').read()
print('=== 备赛资料索引.html ===')
ok = True
for t in ['div', 'section', 'table', 'a', 'p', 'span', 'tr', 'td']:
    o = len(re.findall(r'<%s[\s>]' % t, h))
    c = len(re.findall(r'</%s>' % t, h))
    flag = 'OK' if o == c else '!! 不匹配'
    if o != c:
        ok = False
    print('  %-8s open=%-4d close=%-4d %s' % (t, o, c, flag))
print('  资料卡片数: %d' % len(re.findall(r'class="card"', h)))
print('  外链数:     %d' % len(re.findall(r'href="http', h)))
print('  章节锚点:   %d' % len(re.findall(r'<section id="s\d+"', h)))
print('  目录项:     %d' % len(re.findall(r'nav\.toc', h)))
print('  -> %s' % ('标签配对通过' if ok else '存在不匹配，需修复'))

s = open(L, encoding='utf-8').read()
print('\n=== 学习报告-自评审与十轮迭代记录.md ===')
print('  字符数: %d' % len(s))
print('  标题数: %d' % len(re.findall(r'(?m)^#{1,3} ', s)))
print('  表格行: %d' % len(re.findall(r'(?m)^\|', s)))
print('  迭代轮次: v1..v30 齐全 = %s'
      % all(('v%d' % i) in s.replace('**', '') for i in range(1, 31)))
