T=[]; s=["\t.text"]
def t(name,body,rep=16):
    f=f"m{len(T)}"; T.append((name,f,rep)); s.append(f"\t.balign 16\n\t.globl _{f}\n_{f}:\n\tlea _buf,%a0\n\tmove.l #1999,%d7\n\t.balign 16\n1:\n\t.rept {rep}\n\t{body}\n\t.endr\n\tsubq.l #1,%d7\n\tbpl.s 1b\n\trts")
t("empty","",0)
for sz in "wl":
    for o in (0,1,2,3,13,15):
        t(f"load.{sz} +{o}",f"move.{sz} ({o},%a0),%d0"); t(f"store.{sz} +{o}",f"move.{sz} %d0,({o},%a0)")
        t(f"stsp.{sz} +{o}",f"move.{sz} %d0,({o},%a0)\n\tadd.l %d1,%d2\n\tadd.l %d2,%d3\n\tadd.l %d3,%d4\n\tadd.l %d4,%d5",8)
open("misaligned.s","w").write("\n".join(s)+"\n\t.bss\n\t.balign 16\n\t.globl _buf\n_buf:\t.space 64\n")
open("misaligned.c","w").write('''#include <stdio.h>
#include <exec/io.h>
#include <devices/timer.h>
#include <proto/exec.h>
#include <proto/timer.h>
struct Device *TimerBase; static struct timerequest tr;
'''+"".join(f"extern void {f}(void);\n" for _,f,_ in T)+"static const struct{const char*n;void(*f)(void);int l;}T[]={"+",".join(f'{{"{n}",{f},{l}}}' for n,f,l in T)+'''};
static double go(void(*f)(void)){struct EClockVal a,b;double best=1e9;int r;for(r=0;r<9;r++){ULONG fr;double c;Forbid();ReadEClock(&a);__asm volatile("movem.l %%d2-%%d7/%%a2-%%a6,-(%%sp)\\n jsr (%0)\\n movem.l (%%sp)+,%%d2-%%d7/%%a2-%%a6"::"a"(f):"d0","d1","a0","a1","memory");fr=ReadEClock(&b);Permit();c=(double)(b.ev_lo-a.ev_lo)*50e6/fr/2000;if(c<best)best=c;}return best;}
int main(void){unsigned i;double e;OpenDevice((STRPTR)"timer.device",UNIT_ECLOCK,(struct IORequest*)&tr,0);TimerBase=tr.tr_node.io_Device;e=go(T[0].f);printf("empty loop %ld/100\\n",(long)(e*100+.5));
for(i=1;i<sizeof T/sizeof*T;i++)printf("%-14s %6ld\\n",T[i].n,(long)((go(T[i].f)-e)/T[i].l*100+.5));CloseDevice((struct IORequest*)&tr);return 0;}
''')
