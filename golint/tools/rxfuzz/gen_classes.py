# Random regexp patterns (hex, one per line) weighted to character classes, flags, repeats and
# the escapes the two checkers look at: tools/rxfuzz/run.sh.
import random, sys
seed=int(sys.argv[1]); n=int(sys.argv[2])
random.seed(seed)
cls=['a','b','c','z','A','Z','0','9','5','_','-','.',' ','!','$','%','&','#','@','~','^','|','+','=','<','>','`','\\d','\\D','\\w','\\W','\\s','\\S','\\t','\\n','\\r','\\v','\\f','\\.','\\-','\\]','\\[','\\\\','\\|','\\+','\\=','\\<','\\>','\\$','\\^','\\~','\\x41','\\x{61}','\\x{7a}','\\x{-1}','\\x{FFFFFFFFF}','\\101','\\0','\\7','\\177','[:alpha:]','[:^digit:]','é','ß','❤','α','ω','\\é','\\«','«','\\pL','a-z','0-9','A-Z','!-/','\\x00-\\x7f','\\d-x','a-\\d','\\.-z',']','[','\\Q','\x00','\x7f','\x80']
top=['a','b','ab','abc','http','https','x','.','^','$','|','*','+','?','{2}','{0,1}','{1,}','{0,}','{0}','{1}','{3,5}','(?:','(?i)','(?i:','(?-i)','(?s:','(?is)','(?im-s:','(?-m)','(?ii)','(?i-i)','(','(?P<n>',')','\\.','\\&','\\#','\\!','\\@','\\%','\\<','\\>','\\:','\\;','\\/','\\,','\\=','\\d','\\w',' ','  ','foo','xfoo','é','❤']
def cc():
    s='[' + random.choice(['','^'])
    for _ in range(random.randint(0,5)): s+=random.choice(cls)
    return s+random.choice([']',']',']',''])
for _ in range(n):
    k=random.randint(1,10)
    s=''.join(cc() if random.random()<0.35 else random.choice(top) for _ in range(k))
    print(s.encode('utf-8','surrogateescape').hex())
