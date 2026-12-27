from reportlab.platypus import SimpleDocTemplate, Paragraph, Preformatted, PageBreak
from reportlab.lib.styles import getSampleStyleSheet
import re
S = getSampleStyleSheet(); story=[]
for name in ['MEMO','ANSWERS','DATA_QUALITY','UNIT_ECONOMICS','EXPERIMENT','AI_JUDGMENT']:
    code=False
    for l in open(name+'.md', encoding='utf-8'):
        l=l.rstrip().replace('₹','Rs ')
        if l.startswith('```'): code=not code; continue
        if code: story.append(Preformatted(l, S['Code'], maxLineLength=88, newLineChars='')); continue
        if not l or l.startswith('|---'): continue
        h=len(l)-len(l.lstrip('#'))
        t=l.lstrip('# ').replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')
        t=re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',t)
        story.append(Paragraph(t, S['Heading%d'%h] if h else S['BodyText']))
    story.append(PageBreak())
SimpleDocTemplate('REPORT.pdf', leftMargin=50, rightMargin=50, topMargin=40, bottomMargin=40).build(story[:-1])
