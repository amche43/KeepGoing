"""Local desktop activity summaries. No prompts, file names or session IDs."""
import csv,json,re,time
from urllib.request import Request,urlopen
from urllib.error import HTTPError

VERSION='2.0.0-rc.2'
REPO='amche43/KeepGoing'
RELEASES='https://github.com/'+REPO+'/releases'
DEFAULTS=dict(sound=True,tray=True,quiet=False,start='22:00',end='08:00',retain=100)
HEADERS=('结束时间','运行模式','轮次','结果','开始时间','用时秒','重试排期','分类')
KINDS=('标记完成','队列结束','达到上限','人工处理','运行异常','已停止','急停记录')

def minute(value):
    if not isinstance(value,str) or not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',value):
        raise ValueError('请输入 24 小时制时间，如 22:30。')
    return int(value[:2])*60+int(value[-2:])

def validate(options):
    if not isinstance(options,dict) or options.keys()!=DEFAULTS.keys():raise ValueError('配置字段不匹配。')
    if any(type(options[k]) is not type(v) for k,v in DEFAULTS.items()):raise ValueError('配置类型不匹配。')
    a,b=minute(options['start']),minute(options['end'])
    if options['quiet'] and a==b:raise ValueError('免打扰开始和结束时间不能相同。')
    if options['retain'] not in (50,100,300):raise ValueError('记录条数无效。')
    return dict(options)

def quiet(options,now=None):
    if not options['quiet']:return False
    now=now or time.localtime()
    m=now.tm_hour*60+now.tm_min
    a,b=minute(options['start']),minute(options['end'])
    return a<=m<b if a<b else m>=a or m<b

def classify(state,profile=''):
    if profile=='紧急停止':return '急停记录'
    if state.startswith(('检测到结束标记','回复表示任务已完成')):return '标记完成'
    if state.startswith('队列结束'):return '队列结束'
    if '轮数上限' in state:return '达到上限'
    if state.startswith(('已停止','命中停止','命中自定义')):return '已停止'
    if any(x in state for x in ('失败','重复','循环','相同','额度','限流','超限','网络中断','超时','未收到')):return '运行异常'
    return '人工处理'

def search(rows,term='',kind='全部'):
    out=[]
    for raw in rows:
        if not isinstance(raw,list) or len(raw)<4:continue
        row=list(map(str,raw[:7]))
        row+=['—']*(7-len(row))
        row.append(classify(row[3],row[1]))
        if kind not in ('全部',row[-1]) or term.strip().casefold() not in ' '.join(row).casefold():continue
        out.append(row)
    return out

def summary(rows):
    tasks=[r for r in rows if r[-1]!='急停记录']
    total=sum(int(r[2]) for r in tasks if r[2].isdecimal())
    durations=[int(r[5]) for r in tasks if r[5].isdecimal()]
    seconds=sum(durations)
    elapsed=f'{seconds//3600:02}:{seconds//60%60:02}:{seconds%60:02}' if durations else '—'
    return f'任务 {len(tasks)}    标记完成 {sum(r[-1]=="标记完成" for r in tasks)}    异常 {sum(r[-1]=="运行异常" for r in tasks)}    共 {total} 轮    累计用时 {elapsed}'

def export(path,rows,translate=str):
    def cell(x):
        s=str(x)
        return "'"+s if s.lstrip().startswith(('=','+','-','@')) or s.startswith(('\t','\r','\n')) else s
    with open(path,'w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(list(map(translate,HEADERS)))
        w.writerows([cell(x) for x in row] for row in rows)

def stable(tag):
    m=re.fullmatch(r'v?(\d+)\.(\d+)(?:\.(\d+))?',str(tag))
    if not m:raise ValueError('无法识别发布版本。')
    return tuple(int(x or 0) for x in m.groups())

def check_release():
    req=Request('https://api.github.com/repos/'+REPO+'/releases/latest',headers={'User-Agent':'KeepGoing/'+VERSION})
    try:
        with urlopen(req,timeout=8) as r:data=json.loads(r.read(512000))
        tag=data['tag_name']
        base,_,suffix=VERSION.partition('-')
        newer=stable(tag)>stable(base) or (bool(suffix) and stable(tag)==stable(base))
        return ('发现较新正式版 ' if newer else '未发现更高版本，最新正式版 ')+tag
    except HTTPError as e:
        return '未找到可访问的正式发布。' if e.code==404 else 'GitHub 请求失败，请稍后重试。'
    except (ValueError,OSError,KeyError,TypeError):return '无法获取版本信息，请稍后重试。'
