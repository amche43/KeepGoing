"""Bounded conditional prefix for a desktop queue. Indices count follow-ups."""
PASS='【通过】'
FAIL='【未通过】'
PROTOCOL='请说明本轮实际执行的检查及依据。只在有明确结果时，末行单独写【通过】或【未通过】。无法验证时写【待确认】，不要猜测。'

def decide(answer,index,budget):
    if budget is None:return 'linear'
    if not 0<=index<=budget:raise ValueError('条件步骤越界')
    text=answer.strip()
    end=text.splitlines()[-1].strip() if text else ''
    if sum(text.count(m) for m in (PASS,FAIL,'[PASS]','[FAIL]'))!=1 or end not in (PASS,FAIL,'[PASS]','[FAIL]') or text.count(chr(96)*3)%2:
        return 'unknown'
    if end in (PASS,'[PASS]'):return 'pass'
    return 'repair' if index<budget else 'exhausted'

def remaining(budget,index):
    return None if budget is None or index>budget else budget-index
