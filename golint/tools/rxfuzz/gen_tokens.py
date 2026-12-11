# Random regexp patterns (hex, one per line) from quasilyte/regex/syntax's tokens: tools/rxfuzz/run.sh.
import random, sys
seed=int(sys.argv[1]); n=int(sys.argv[2])
random.seed(seed)
atoms=['a','b','x','0','9','-','_',' ','.','^','$','|','*','+','?','(',')','[',']','[^','{','}','{2}','{1,}','{0,1}','{0}','{1}','{2,3}','{,2}','\\','\\d','\\w','\\s','\\D','\\W','\\S','\\.','\\-','\\]','\\[','\\x41','\\x{61}','\\x{','\\x','\\101','\\0','\\7','\\Q','\\E','\\pL','\\p{Greek}','\\P{L}','\\p','(?:','(?i)','(?i:','(?-i)','(?s-m:','(?P<n>','(?<n>',"(?'n'",'(?>','(?=','(?!','(?<=','(?<!','(?#c)','[:alpha:]','[[:digit:]]','[[:^space:]]','é','❤','\xff','\\é','\\&','\\#','\\/','\\,','\\=','\\:','\\<','\\>','a-z','0-9','!','%','\\t','\\n','A','Z','\\|','\\+','(?','(?P','(?P=n)','(?)','((','))','||','a|b','http|https','foo|xfoo','\\x{zz}','\\x{-1}','\\x{110000}','\\777','\\12','\\x4']
for _ in range(n):
    k=random.randint(1,12)
    s=''.join(random.choice(atoms) for _ in range(k))
    print(s.encode('utf-8','surrogateescape').hex() if '\xff' not in s else s.replace('\xff','\udcff').encode('utf-8','surrogateescape').hex())
