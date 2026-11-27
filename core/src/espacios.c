#include "interno.h"
/* §I.4–I.9: E y K son inmutables dentro de un modo; sólo b(t) se refresca.
 * El patrón incluye ambos estados de ramas y saturadores, aunque una entrada
 * valga cero ahora. Los productos conservan el orden de columnas original. */
static void marcar(ks_circuito *c,int fila,int columna) {
    if(fila>=0&&columna>=0)c->mascara_lineal[(size_t)fila*c->n+columna]=1;
}
static void rhs_actual(ks_circuito *c,double t,int lado,double *b) {
    int id,j,n=c->n;memset(b,0,(size_t)n*sizeof(double));
    for(id=0;id<c->nc;id++) {
        Componente *m=&c->comp[id];ks_config *q=&m->cfg;
        int tipo=q->tipo,y=m->salida,r=m->rama;
        if(m->externo) {
            ModeloExterno *e=m->externo;
            for(j=0;j<e->contrato.puertos+e->contrato.internas;j++)if(e->mapa[j]>=0)b[e->mapa[j]]+=e->b[j];
        }else if(tipo==KS_V||tipo==KS_VELOCIDAD||tipo==KS_AMPERIMETRO) {
            if(q->entradas[0]<0)b[r]=tipo==KS_AMPERIMETRO?0:ks_onda_valor(m,t,lado);
        }else if(tipo==KS_I||tipo==KS_PAR) {
            if(q->entradas[0]<0) {
                double v=ks_onda_valor(m,t,lado);int a=c->nodos[q->nodos[0]].z,d=c->nodos[q->nodos[1]].z;
                if(a>=0)b[a]-=v;
                if(d>=0)b[d]+=v;
            }
        }else if(tipo==KS_CONSTANTE)b[y]=ks_onda_valor(m,t,lado);
        else if(tipo==KS_DIODO||tipo==KS_SCR||tipo==KS_CANAL_IGBT||tipo==KS_INTERRUPTOR) {
            if(m->modo&&!(c->complementarios&&c->complementarios[id]))b[r]=tipo==KS_INTERRUPTOR?0:q->p[2]*(1-q->p[0]*q->p[1]);
        }else if(tipo==KS_HALL||tipo==KS_COMPARADOR)b[y]=m->modo;
        else if(tipo==KS_SATURACION){if(m->modo)b[y]=q->p[m->modo<0?0:1];}
        else if((tipo>=KS_PI&&tipo<=KS_TIEMPO_MUERTO)||tipo==KS_PLL)b[y]=m->retenido;
    }
}
static void marcar_nl(ks_circuito *c,int fila,int columna) {
    if(fila>=0&&columna>=0)c->mascara_no_lineal[(size_t)fila*c->n+columna]=1;
}
int ks_matrices(ks_circuito *c,double t,int lado,double **e,double **k,double *b) {
    int n=c->n,i,j,nuevo=0;size_t n2=(size_t)n*n,p;
    if(c->mat_n!=n||c->mat_nc!=c->nc) {
        c->mat_valida=0;c->patron_valido=0;
        if(ks_reservar((void**)&c->mat_mem,&c->cap_mat,2*n2,sizeof(double))||
           ks_reservar((void**)&c->modos_lineales,&c->cap_modos_lineales,2*(size_t)c->nc,sizeof(int))||
           ks_reservar((void**)&c->pos_lineales,&c->cap_pos_lineales,n2,sizeof(size_t))||
           ks_reservar((void**)&c->mascara_lineal,&c->cap_mascara_lineal,n2,1)||
           ks_reservar((void**)&c->filas_nl,&c->cap_filas_nl,n,1)||
           ks_reservar((void**)&c->mascara_no_lineal,&c->cap_mascara_no_lineal,n2,1)||
           ks_reservar((void**)&c->pos_no_lineales,&c->cap_pos_no_lineales,n2,sizeof(size_t)))return ks_error(c,"Sin memoria de matrices constantes");
        c->mat_n=n;c->mat_nc=c->nc;
        memset(c->mascara_no_lineal,0,n2);
        memset(c->mascara_lineal,0,n2);memset(c->filas_nl,0,(size_t)n);
        nuevo=1;
    }
    for(i=0;i<c->nc&&!nuevo;i++)if(c->modos_lineales[i]!=c->comp[i].modo||c->modos_lineales[c->nc+i]!=(c->complementarios?c->complementarios[i]:0))nuevo=1;
    if(!c->mat_valida||nuevo) {
        ks_estampar_directo(c,t,lado,c->mat_valida?NULL:c->mat_mem,c->mat_mem+n2,b);
        for(i=0;i<c->nc;i++){c->modos_lineales[i]=c->comp[i].modo;c->modos_lineales[c->nc+i]=c->complementarios?c->complementarios[i]:0;}
        c->mat_valida=1;
        if(!c->patron_valido) {
            for(p=0;p<n2;p++)if(c->mat_mem[p]!=0||c->mat_mem[n2+p]!=0)c->mascara_lineal[p]=1;
            for(i=0;i<c->nc;i++) {
                Componente *m=&c->comp[i];ks_config *q=&m->cfg;int tipo=q->tipo;
                if(tipo==KS_INTERRUPTOR||tipo==KS_DIODO||tipo==KS_SCR||tipo==KS_CANAL_IGBT) {
                    marcar(c,m->rama,m->rama);marcar(c,m->rama,c->nodos[q->nodos[0]].z);marcar(c,m->rama,c->nodos[q->nodos[1]].z);
                    c->filas_nl[m->rama]=1;
                    marcar_nl(c,m->rama,m->rama);marcar_nl(c,m->rama,c->nodos[q->nodos[0]].z);marcar_nl(c,m->rama,c->nodos[q->nodos[1]].z);
                }
                if(tipo==KS_SATURACION&&q->entradas[0]>=0)marcar(c,m->salida,c->comp[q->entradas[0]].salida);
                if(tipo==KS_SHOCKLEY){c->filas_nl[m->estado]=1;marcar_nl(c,m->estado,m->estado);}
                if(tipo==KS_PRODUCTO||(tipo>=KS_PARK&&tipo<=KS_MODULADOR_TRIFASICO)) {
                    c->filas_nl[m->salida]=1;
                    for(j=0;j<4;j++)if(q->entradas[j]>=0)marcar_nl(c,m->salida,c->comp[q->entradas[j]].salida);
                }
                if(m->externo&&m->externo->contrato.no_lineal) {
                    int local=m->externo->contrato.puertos+m->externo->contrato.internas,l;
                    for(j=0;j<local;j++)if(m->externo->mapa[j]>=0) {
                        c->filas_nl[m->externo->mapa[j]]=1;
                        for(l=0;l<local;l++)marcar_nl(c,m->externo->mapa[j],m->externo->mapa[l]);
                    }
                }
            }
            c->n_pos_lineales=0;
            for(p=0;p<n2;p++)if(c->mascara_lineal[p])c->pos_lineales[c->n_pos_lineales++]=p;
            c->n_pos_no_lineales=0;
            for(p=0;p<n2;p++)if(c->mascara_no_lineal[p])c->pos_no_lineales[c->n_pos_no_lineales++]=p;
            c->patron_valido=1;
        }
    }else rhs_actual(c,t,lado,b);
    *e=c->mat_mem;*k=c->mat_mem+n2;return 0;
}
void ks_estampar(ks_circuito *c,double t,int lado,double *e,double *k,double *b) {
    double *ec,*kc;size_t bytes=(size_t)c->n*c->n*sizeof(double);
    if(ks_matrices(c,t,lado,&ec,&kc,b)){memset(e,0,bytes);memset(k,0,bytes);if(c->n)b[0]=NAN;return;}
    memcpy(e,ec,bytes);memcpy(k,kc,bytes);
}
void ks_limpiar_jacobiano(ks_circuito *c,double *j) {
    size_t p;
    if(!c->patron_valido){memset(j,0,(size_t)c->n*c->n*sizeof(double));return;}
    for(p=0;p<c->n_pos_lineales;p++)j[c->pos_lineales[p]]=0;
    for(p=0;p<c->n_pos_no_lineales;p++)j[c->pos_no_lineales[p]]=0;
}
static int espacio(Espacio *w,size_t dobles,size_t enteros,int nlu) {
    return ks_reservar((void**)&w->datos,&w->capacidad,dobles,sizeof(double))||
           ks_reservar((void**)&w->indices,&w->cap_indices,enteros,sizeof(int))||
           (nlu&&ks_lineal_reservar(&w->lu,nlu));
}
int ks_preparar_espacios(ks_circuito *c) {
    int i,n=c->n;size_t n2=(size_t)n*n;
    if(espacio(&c->w_paso,3*n2+10*(size_t)n,c->nc,n)||
       espacio(&c->w_alg,4*n2+7*(size_t)n,n,n)||
       espacio(&c->w_inicio,10*n2+14*(size_t)n,0,0)||
       espacio(&c->w_denso,3*n2+8*(size_t)n+4*(size_t)c->nc,c->nc,n))return ks_error(c,"Sin memoria de trabajo numérico");
    memset(c->w_paso.datos,0,(3*n2+10*(size_t)n)*sizeof(double));
    c->mat_n=0;c->nr_valido=0;
    if(ks_preparar_superficies(c))return -1;
    if(ks_reservar((void**)&c->modos_work,&c->cap_modos_work,((size_t)c->max_iter_modos+1)*c->nc,sizeof(int)))return ks_error(c,"Sin memoria de historial de modos");
    for(i=0;i<c->nc;i++)if(c->comp[i].externo&&c->comp[i].externo->contrato.no_lineal) {
        ModeloExterno *m=c->comp[i].externo;size_t local=(size_t)m->contrato.puertos+m->contrato.internas;
        if(ks_reservar((void**)&m->evaluacion,&m->cap_evaluacion,local*local+2*local,sizeof(double)))return ks_error(c,"Sin memoria de evaluación externa");
    }
    return 0;
}
void ks_liberar_espacios(ks_circuito *c) {
    Espacio *w[4]={&c->w_paso,&c->w_alg,&c->w_denso,&c->w_inicio};int i;
    for(i=0;i<4;i++){free(w[i]->datos);free(w[i]->indices);ks_lu_densa.liberar(&w[i]->lu);}
    free(c->superficies);
    free(c->modos_work);free(c->modos_lineales);
    free(c->pos_no_lineales);free(c->mascara_no_lineal);
    free(c->mat_mem);free(c->pos_lineales);free(c->mascara_lineal);free(c->filas_nl);
}

/* §VI.2, save/restore: la reutilización numérica también determina el último
 * bit. Copia propia, nunca punteros compartidos entre circuito y respaldo. */
int ks_copiar_lineal(Lineal *d,const Lineal *s) {
    int n=s->capacidad;
    if(n&&ks_lineal_reservar(d,n))return -1;
    if(n){memcpy(d->lu,s->lu,(size_t)n*n*sizeof(double));memcpy(d->piv,s->piv,(size_t)n*sizeof(int));memcpy(d->esc,s->esc,(size_t)n*sizeof(double));}
    if(n){memcpy(d->patron,s->patron,(size_t)n*n*sizeof(int));memcpy(d->filas,s->filas,2*((size_t)n+1)*sizeof(size_t));d->dim=s->dim;}
    return 0;
}
void ks_liberar_cache(Cache *ca,int n) {
    int i;if(!ca)return;
    for(i=0;i<n;i++){ks_lu_densa.liberar(&ca[i].sistema);ks_rango_liberar(&ca[i].rango);free(ca[i].modos);}free(ca);
}
int ks_copiar_cache(Cache **destino,const Cache *origen,int cantidad,int modos) {
    int i;Cache *ca=calloc(MAXIMO((size_t)cantidad,1),sizeof(Cache));
    if(!ca)return -1;
    for(i=0;i<cantidad;i++) {
        ca[i].clave=origen[i].clave;ca[i].uso=origen[i].uso;ca[i].h=origen[i].h;ca[i].metodo=origen[i].metodo;ca[i].valido=origen[i].valido;
        ca[i].modos=calloc(MAXIMO((size_t)modos,1),sizeof(int));
        if(!ca[i].modos||(origen[i].valido&&ks_copiar_lineal(&ca[i].sistema,&origen[i].sistema))){ks_liberar_cache(ca,cantidad);return -1;}
        if(origen[i].valido&&ks_rango_copiar(&ca[i].rango,&origen[i].rango)){ks_liberar_cache(ca,cantidad);return -1;}
        if(origen[i].valido)memcpy(ca[i].modos,origen[i].modos,(size_t)modos*sizeof(int));
    }
    *destino=ca;return 0;
}

/* Norma idéntica de restricciones; los ceros estructurales no se multiplican.
 * La escala conserva términos de cancelación del jacobiano, sin relajar 1e-11. */
double ks_norma_algebraica(ks_circuito *c,const double *k,const double *b,const double *z,double *r,const double *jac) {
    int n=c->n,i;size_t p;double norma=0,*esc=c->w_alg.datos+4*(size_t)n*n+6*(size_t)n;
    for(i=0;i<n;i++){esc[i]=MAXIMO(1e-3,fabs(r[i])+fabs(b[i]));r[i]-=b[i];}
    for(p=0;p<c->n_pos_lineales;p++) {
        size_t q=c->pos_lineales[p];int row=(int)(q/n),col=(int)(q%n);
        if(!c->dinamica[row]){double v=k[q]*z[col];r[row]+=v;esc[row]+=fabs(v);}
    }
    for(p=0;jac&&p<c->n_pos_no_lineales;p++) {
        size_t q=c->pos_no_lineales[p];int row=(int)(q/n),col=(int)(q%n);
        if(!c->dinamica[row])esc[row]+=fabs(jac[q]*z[col]);
    }
    for(i=0;i<n;i++)if(!c->dinamica[i]) {
        if(!isfinite(r[i])||!isfinite(esc[i]))return INFINITY;
        norma=MAXIMO(norma,fabs(r[i])/esc[i]);
    }
    return norma;
}

/* §I.5: una retención o flanco cambia b, no K. Sólo estas filas cambian
 * coeficientes. La comparación completa de modos relevantes evita colisiones. */
int ks_modo_matriz(const Componente *m) {
    int t=m->cfg.tipo;
    return t==KS_INTERRUPTOR||t==KS_DIODO||t==KS_SCR||t==KS_CANAL_IGBT||t==KS_SATURACION?m->modo:0;
}
uint64_t ks_firma_lineal(const ks_circuito *c) {
    uint64_t h=1469598103934665603ULL;int i;
    for(i=0;i<c->nc;i++){h^=(uint64_t)(ks_modo_matriz(&c->comp[i])+2);h*=1099511628211ULL;}
    return h;
}
