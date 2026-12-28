"""Changes the text of a finished program by rule (see README.md, "The pack's own programs, two things changed").

python -I by_rule.py <in.ll> <out.ll> half|zero|safe|halfsafe

`in.ll` is what `dxc -dumpbin` prints of the program; what comes out has to be put together and validated again (IDxcAssembler, IDxcValidator).
half: the long rounding to half by the card's own conversion, rounded to the nearest even before it.  zero: without "nought times anything is nought"
(a check of any other number than the two that are multiplied stays).
safe: as zero, and what is no number is written as nought.  halfsafe: both.  Unused declarations have to go, which is done here too."""
import re
import sys


def zero(t):
    # x == 0 || y == 0 ? 0 : x * y  becomes  x * y. Only where each number that is checked is one of the two that are multiplied: z == 0 ? 0 : x * y
    # is a choice of the program's own and stays.
    D = dict(re.findall(r'(?m)^  (%\d+) = (.*?)(?:  ;.*)?$', t))

    def checked(k):
        # the numbers k says are nought, none if it says anything else
        d = D.get(k, '')
        m = re.match(r'fcmp (?:fast )?(?:oeq|ueq) float (?:(%\d+), 0\.0+e\+00|0\.0+e\+00, (%\d+))$', d)
        if m:
            return {m[1] or m[2]}
        m = re.match(r'or i1 (%\d+), (%\d+)$', d)
        of = [checked(k) for k in m.groups()] if m else []
        return of[0] | of[1] if of and all(of) else set()

    def bare(k):
        # without a change of sign or a size taken, which are nought just when the number is
        m = re.match(r'(?:fsub (?:fast )?float -0\.0+e\+00, (%\d+)|call float @dx\.op\.unary\.f32\(i32 6, float (%\d+)\))$', D.get(k, ''))
        return bare(m[1] or m[2]) if m else k

    def f(m):
        product = re.match(r'fmul (?:fast )?float (\S+), (\S+)$', D.get(m[3], ''))
        those = {bare(k) for k in checked(m[2])}
        if not product or not those or not those <= {bare(k) for k in product.groups()}:
            return m[0]
        return f'{m[1]}select i1 false, float 0.000000e+00, float {m[3]}'

    return re.sub(r'(= )select i1 (%\d+), float 0\.0+e\+00, float (%\d+)', f, t)


def computed(k,D):
    # does this value come from float arithmetic alone (through merges, choices and casts), not from packed whole numbers
    seen=set(); q=[k]; any_=False
    while q:
        k=q.pop()
        if k in seen: continue
        seen.add(k); d=D.get(k,'')
        if re.match(r'(?:f(?:add|sub|mul|div) |call float @dx\.op\.(?:unary|binary|tertiary|dot\d)\.f32|uitofp|sitofp)',d): any_=True; continue
        m=re.match(r'phi (?:float|i32) (.*)',d)
        if m: q+=re.findall(r'\[ (%\d+),',m[1]); continue
        m=re.match(r'select i1 \S+, (?:float|i32) (\S+), (?:float|i32) (\S+)',d)
        if m: q+=[v for v in m.groups() if v[0]=='%']; continue
        m=re.match(r'bitcast (?:float|i32) (%\d+) to',d)
        if m: q.append(m[1]); continue
        if re.match(r'extractvalue %dx\.types\.\w+\.f32',d): continue
        return False
    return any_


def safe(t):
    # as zero, and what is no number is written as nought
    x=zero(t)
    if x==t: return t
    n=[0]; x0=x; D0=dict(re.findall(r'(?m)^  (%\d+) = (.*?)(?:  ;.*)?$',x0))
    def store(m):
        l=m[0]; pre=[]
        def v(k):
            if not computed(k[1],D0): return k[0]
            n[0]+=1; i=n[0]; pre.append(f'  %nan{i} = call i1 @dx.op.isSpecialFloat.f32(i32 8, float {k[1]})  ; IsNaN(value)\n  %out{i} = select i1 %nan{i}, float 0.000000e+00, float {k[1]}\n'); return f'float %out{i}'
        head,args=l.split('(',1); args=re.sub(r'float (%\d+)',v,args); return ''.join(pre)+head+'('+args
    x=re.sub(r'(?m)^  call void @dx\.op\.(?:textureStore|bufferStore|rawBufferStore)\.f32\([^\n]*',store,x)
    if n[0] and 'declare i1 @dx.op.isSpecialFloat.f32(' not in x:
        a=re.search(r'declare float @dx\.op\.(?:unary|binary|tertiary)\.f32\([^\n]*\) (#\d+)',x)[1]; x=x.replace('\ndeclare ',f'\ndeclare i1 @dx.op.isSpecialFloat.f32(i32, float) {a}\n\ndeclare ',1)
    return x


def half(t,quiet=False):
    # the long rounding to half (some 20 operations) by the card's own conversion, rounded to the nearest even before it
    n=0; D={}
    for m in re.finditer(r'(?m)^  (%\d+) = (.*?)(?:  ;.*)?$',t): D[m[1]]=m[2]
    for m in list(re.finditer(r'(?m)^  (%\d+) = sub i32 (%\d+), 939524096$',t)):
        a=m[2]; nan=[k for k,v in D.items() if v==f'icmp ugt i32 {a}, 2139095040']
        if not nan: continue
        r=[k for k,v in D.items() if v.startswith(f'select i1 {nan[0]}, i32 ')]
        if len(r)!=1: continue
        n+=1; i=n; L=[l for l in re.findall(r'(?m)^  '+r[0]+r' = select[^\n]*$',t)]
        t=t.replace(L[0],f'  %hA{i} = lshr i32 {a}, 13\n  %hB{i} = and i32 %hA{i}, 1\n  %hC{i} = add i32 {a}, 4095\n  %hD{i} = add i32 %hC{i}, %hB{i}\n  %hE{i} = and i32 %hD{i}, -8192\n  %hF{i} = bitcast i32 %hE{i} to float\n  %hG{i} = call i32 @dx.op.legacyF32ToF16(i32 130, float %hF{i})  ; LegacyF32ToF16(value)\n  {r[0]} = '+(f'select i1 {nan[0]}, i32 0, i32 %hG{i}' if quiet else f'or i32 %hG{i}, 0'),1)
    if n and 'declare i32 @dx.op.legacyF32ToF16(' not in t:
        a=re.search(r'declare float @dx\.op\.(?:unary|binary|tertiary)\.f32\([^\n]*\) (#\d+)',t)[1]; t=t.replace('\ndeclare ',f'\ndeclare i32 @dx.op.legacyF32ToF16(i32, float) {a}\n\ndeclare ',1)
    return t


def unused(t):
    for m in re.findall(r'^declare [^\n]*?@([\w.]+)\(', t, re.M):
        if len(re.findall(re.escape('@' + m + '('), t)) == 1:
            t = re.sub(r'(?m)^; Function Attrs:[^\n]*\ndeclare [^\n]*?@' + re.escape(m) + r'\([^\n]*\n', '', t)
    return t


RULES = {'half': half, 'zero': zero, 'safe': safe, 'halfsafe': lambda t: safe(half(t, True))}
if __name__ == '__main__':
    with open(sys.argv[1], encoding='utf8') as f:
        text = f.read()
    with open(sys.argv[2], 'w', encoding='utf8', newline='\n') as f:
        f.write(unused(RULES[sys.argv[3]](text)))
