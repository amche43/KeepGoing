import json,os,re,sys
from pathlib import Path

def load_locale(base):
    pref=Path(os.getenv('LOCALAPPDATA',str(Path.home())))/'KeepGoing'/'language.txt'
    try:language=pref.read_text('ascii').strip()
    except (OSError,ValueError):language='zh'
    if '--en' in sys.argv:language='en'
    if '--zh' in sys.argv:language='zh'
    if language!='en':return 'zh',pref,lambda value:value
    labels=json.loads((base/'en.json').read_text('utf8'))
    pattern=re.compile('|'.join(map(re.escape,sorted(labels,key=len,reverse=True))))
    def translate(value):
        if not isinstance(value,str):return value
        if value in labels:return labels[value]
        return pattern.sub(lambda match:labels[match.group()],value)
    return 'en',pref,translate
