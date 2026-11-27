#include "interno.h"
/* §II.4.3 y §I.9: limitación de la iteración, sin cambiar I(vj) ni su
 * jacobiano. Inspirada en DEVpnjlim de Berkeley SPICE/ngspice, devsup.c:
 * https://github.com/ngspice/ngspice/blob/master/src/spicelib/devices/devsup.c
 * vcrit = nVT log(nVT/(sqrt(2) Is)); se evalúa con logaritmos separados. */
double ks_pnjlim(double nuevo,double previo,double vt,double is) {
    double crit=vt*(log(vt)-log(is)-.5*log(2.0));
    if(nuevo>crit&&fabs(nuevo-previo)>2*vt) {
        if(previo>0) {
            double arg=(nuevo-previo)/vt;
            nuevo=arg> -1?previo+vt*log1p(arg):crit;
        }else nuevo=vt*(log(nuevo)-log(vt));
    }else if(nuevo<0) {
        double limite=previo>0?-previo-1:2*previo-1;
        if(nuevo<limite)nuevo=limite;
    }
    return nuevo;
}
double ks_amortiguar_union(const ks_circuito *c,const double *z,const double *delta) {
    double alpha=1;int i;
    if(!c->nshockley)return alpha;
    for(i=0;i<c->nc;i++)if(c->comp[i].cfg.tipo==KS_SHOCKLEY) {
        const Componente *m=&c->comp[i];int j=m->estado;double d=delta[j];
        if(d!=0) {
            double candidato=z[j]+d;
            double v=ks_pnjlim(candidato,z[j],m->cfg.p[1]*m->cfg.p[2],m->cfg.p[0]);
            /* Si no hubo limitación no reconstruir delta: una corrección
             * sub-ULP de esta unión no debe frenar las demás incógnitas. */
            if(v!=candidato) {
                double razon=(v-z[j])/d;
                if(isfinite(razon))alpha=MINIMO(alpha,MAXIMO(0,razon));
            }
        }
    }
    return alpha;
}
