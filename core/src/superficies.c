#include "interno.h"
/* §I.10: límites declarados para señales periódicas; PWM/relojes ya tienen
 * flancos canónicos en la cola y no requieren subdividir relojes inertes. */
int ks_preparar_superficies(ks_circuito *c) {
    int i;int *ids=malloc(MAXIMO((size_t)c->nc,1)*sizeof(int));
    if(!ids)return ks_error(c,"Sin memoria de superficies");
    free(c->superficies);c->superficies=ids;c->nsuperficies=0;c->nshockley=0;c->curva_control=c->hay_seno=0;c->limite_periodico=INFINITY;
    for(i=0;i<c->nc;i++) {
        Componente *m=&c->comp[i];int t=m->cfg.tipo;
        if(t==KS_SHOCKLEY)c->nshockley++;
        if(t==KS_INTERRUPTOR||t==KS_DIODO||t==KS_SCR||t==KS_CANAL_IGBT||t==KS_SATURACION||t==KS_COMPARADOR||t==KS_HALL||t==KS_MODULADOR_TRIFASICO||(m->externo&&m->externo->eventos_angulares))ids[c->nsuperficies++]=i;
        if(t==KS_COMPARADOR||t==KS_SATURACION)c->curva_control=1;
        if((t==KS_V||t==KS_I||t==KS_CONSTANTE||t==KS_PAR||t==KS_VELOCIDAD)&&(m->cfg.onda==KS_SENO_PICO||m->cfg.onda==KS_SENO_RMS)&&m->cfg.p[1]>0) {
            c->hay_seno=1;c->limite_periodico=MINIMO(c->limite_periodico,1/(8*m->cfg.p[1]));
        }
    }
    if(!c->nsuperficies)c->limite_periodico=INFINITY;
    return 0;
}
/* Valores analíticos de fuentes y su DAG algebraico simple durante la búsqueda.
 * No se confirma estado, reloj ni modo. Los estados continuos se interpolan. */
void ks_fuentes_densas(ks_circuito *c,double t,int lado,double *z) {
    int i,j;if(!c->hay_seno)return;
    for(i=0;i<c->norden;i++) {
        Componente *m=&c->comp[c->orden_senales[i]];ks_config *q=&m->cfg;double v;
        if(q->tipo==KS_CONSTANTE)z[m->salida]=ks_onda_valor(m,t,lado);
        else if(q->tipo==KS_GANANCIA)z[m->salida]=q->p[0]*ks_senal(c,q->entradas[0],z);
        else if(q->tipo==KS_SUMA){v=0;for(j=0;j<8;j++)v+=q->p[j]*ks_senal(c,q->entradas[j],z);z[m->salida]=v;}
        else if(q->tipo==KS_PRODUCTO)z[m->salida]=ks_senal(c,q->entradas[0],z)*ks_senal(c,q->entradas[1],z);
    }
}
