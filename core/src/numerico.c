#include "interno.h"
int ks_es_no_lineal(const ks_circuito *c) {
    int i;
    if(c->complementarios)return 1;
    for(i=0;i<c->nc;i++)if(c->comp[i].cfg.tipo==KS_SHOCKLEY||c->comp[i].cfg.tipo==KS_PRODUCTO||(c->comp[i].cfg.tipo>=KS_PARK&&c->comp[i].cfg.tipo<=KS_MODULADOR_TRIFASICO)||(c->comp[i].externo&&c->comp[i].externo->contrato.no_lineal))return 1;
    return 0;
}
static uint64_t firma(const ks_circuito *c) {
    uint64_t h=1469598103934665603ULL;
    int i;
    for(i=0;i<c->nc;i++) {
        h^=(uint64_t)(c->comp[i].modo+2);
        h*=1099511628211ULL;
    }
    return h;
}
static int diagnostico(ks_circuito *c,const char *causa) {
    size_t len;
    int i;
    ks_error(c,"%s en t=%.17g. Componentes:",causa,c->t);
    len=strlen(c->error);
    for(i=0;i<c->nc&&len+KS_NOMBRE+2<sizeof(c->error);i++)len+=(size_t)snprintf(c->error+len,sizeof(c->error)-len," %s",c->comp[i].nombre);
    return -1;
}
/* §III.12: criterio de Newton por el residual del descriptor. Un potencial
 * algebraico con alta impedancia puede oscilar al nivel de redondeo aunque
 * satisfaga F=0. Las IC se imponen exactamente; las restricciones derivadas
 * se resuelven en el sistema aumentado con el criterio de rango existente. */
static double residuo_inicial(ks_circuito *c,double t,const double *e,const double *k,const double *b,const double *z,const double *dz,double *nr,double *jac) {
    (void)e;(void)dz;
    ks_no_lineal(c,t,z,nr,jac);
    return ks_norma_algebraica(c,k,b,z,nr,jac);
}
/* §I.6 y §III.12: F=0, estados impuestos y derivadas de restricciones
 * algebraicas. Sólo se permiten derivadas libres, nunca potenciales libres.
 * La diferenciación de KCL permite el tercer modo DCM con iL=0, vL=0. */
static int consistente_directo(ks_circuito *c,double t,int lado,double *z) {
    c->rendimiento[4]++;
    int punto_singular=0;
    if(c->iniciado&&c->masa_comprobada&&c->masa_regular&&!c->complementarios) {
        int rc_algebraico=ks_algebraico(c,t,lado,z);
        if(!rc_algebraico)return 0;
        punto_singular=rc_algebraico==-2;
    }
    int n=c->n,nn=2*n,i,j,row,it,nl=ks_es_no_lineal(c),rc=-1;
    size_t n2=(size_t)n*n;
    double *buf=c->w_inicio.datos,*a,*rhs;
    double *e,*k,*jac,*b,*nr,*der,*hold,*zn;
    if(!buf)return ks_error(c,"Sin memoria de inicialización");
    a=buf+6*n2+12*(size_t)n;rhs=a+4*n2;
    e=buf;
    k=e+n2;
    jac=k+n2;
    b=jac+n2;
    nr=b+n;
    der=nr+n;
    hold=der+n;
    zn=hold+n;
    memset(der,0,(size_t)n*sizeof(double));
    memcpy(hold,z,(size_t)n*sizeof(double));
    ks_estampar(c,t,lado,e,k,b);
    /* §I.6 / §III.12: ruta de índice 1. Primero se determina el punto físico
     * con G(z)=0 e IC, sin mezclar derivadas grandes con corrientes nulas.
     * Sólo se usa si el bloque de masa diferencial es no singular. Los modos
     * de índice 2 (por ejemplo DCM) conservan el sistema aumentado. */
    int masa_regular=1;
    if(!c->masa_comprobada) {
    int nd=c->nd,*indices=malloc(MAXIMO((size_t)c->nd,1)*sizeof(int));
    double *masa=malloc(MAXIMO((size_t)c->nd*c->nd,1)*sizeof(double));
    Lineal prueba_masa= {
        0
    };
    if(!indices||!masa) {
        free(indices);
        free(masa);
        return ks_error(c,"Sin memoria de masa diferencial");
    }
    for(i=0,j=0;i<n;i++)if(c->dinamica[i])indices[j++]=i;
    for(i=0;i<nd;i++)for(j=0;j<nd;j++)masa[(size_t)i*nd+j]=e[(size_t)indices[i]*n+indices[j]];
    if(nd)c->rendimiento[3]++;
    if(nd&&ks_factorizar(c,&prueba_masa,masa,nd))masa_regular=0;
    ks_lu_densa.liberar(&prueba_masa);
    free(indices);
    free(masa);
    c->masa_regular=masa_regular;
    c->masa_comprobada=1;
    }
    masa_regular=c->masa_regular;
    for(i=0;i<c->nc;i++) {
        Componente *m=&c->comp[i];
        int tipo=m->cfg.tipo,pa=m->cfg.nodos[0],pb=m->cfg.nodos[1];
        double v=ks_onda_derivada(m,t,lado);
        if(m->cfg.entradas[0]>=0)continue;
        if(tipo==KS_V||tipo==KS_VELOCIDAD)der[m->rama]=v;
        if(tipo==KS_CONSTANTE)der[m->salida]=v;
        if(tipo==KS_I||tipo==KS_PAR) {
            if(c->nodos[pa].z>=0)der[c->nodos[pa].z]-=v;
            if(c->nodos[pb].z>=0)der[c->nodos[pb].z]+=v;
        }
    }
    int maximo=c->en_homotopia?c->newton_limites[3]:c->newton_limites[2];
    for(it=0;it<(nl?maximo:1);it++) {
        memset(a,0,(size_t)nn*nn*sizeof(double));
        memset(rhs,0,(size_t)nn*sizeof(double));
        memset(nr,0,(size_t)n*sizeof(double));
        memset(jac,0,n2*sizeof(double));
        if(nl)ks_no_lineal(c,t,z,nr,jac);
        {
            int invalido=0;
            for(i=0;i<n;i++)if(!isfinite(nr[i]))invalido=1;
            for(i=0;i<n*n;i++)if(!isfinite(jac[i]))invalido=1;
            if(invalido) {
                rc=-4;
                break;
            }
        }
        int punto_regular=0;
        if(masa_regular&&!punto_singular) {
            row=0;
            for(i=0;i<n;i++)if(c->dinamica[i]) {
                a[(size_t)row*n+i]=1;
                rhs[row++]=c->nshockley?hold[i]-z[i]:hold[i];
            }
            for(i=0;i<n;i++)if(!c->dinamica[i]) {
                long double v=(long double)b[i]-nr[i];
                rhs[row]=b[i]-nr[i];
                for(j=0;j<n;j++) {
                    a[(size_t)row*n+j]=k[(size_t)i*n+j]+jac[(size_t)i*n+j];
                    if(c->nshockley)v-=(long double)k[(size_t)i*n+j]*z[j];
                    else rhs[row]+=jac[(size_t)i*n+j]*z[j];
                }
                if(c->nshockley)rhs[row]=(double)v;
                row++;
            }
            if(!ks_rango(c,a,rhs,n,n,1e-13)) {
                punto_regular=1;
                rc=0;
            }
        }
        if(!punto_regular) {
            memset(a,0,(size_t)nn*nn*sizeof(double));
            memset(rhs,0,(size_t)nn*sizeof(double));
            for(i=0;i<n;i++) {
                rhs[i]=b[i]-nr[i];
                long double v=(long double)b[i]-nr[i];
                for(j=0;j<n;j++) {
                    a[i*nn+j]=k[i*n+j]+jac[i*n+j];
                    a[i*nn+n+j]=e[i*n+j];
                    if(c->nshockley)v-=(long double)k[i*n+j]*z[j];
                    else rhs[i]+=jac[i*n+j]*z[j];
                }
                if(c->nshockley)rhs[i]=(double)v;
            }
            row=n;
            for(i=0;i<n;i++)if(c->dinamica[i]) {
                a[row*nn+i]=1;
                rhs[row++]=c->nshockley?hold[i]-z[i]:hold[i];
            }
            for(i=0;i<n;i++)if(!c->dinamica[i]) {
                for(j=0;j<n;j++)a[row*nn+n+j]=k[i*n+j]+jac[i*n+j];
                rhs[row++]=der[i];
            }
            rc=ks_rango(c,a,rhs,nn,n,1e-13);
        }
        if(rc)break;
        for(i=0;i<n;i++)if(!isfinite(rhs[i]))rc=-4;
        if(rc)break;
        /* §I.9 / §II.4.3: corrección Newton, no resta de dos soluciones
         * absolutas grandes; evita estancamiento de restricciones C/V a cero. */
        if(c->nshockley)for(i=0;i<n;i++)zn[i]=z[i]+rhs[i];
        else memcpy(zn,rhs,(size_t)n*sizeof(double));
        /* §III.12: IC impuestas preservadas exactamente durante la proyección. */ for(i=0;i<n;i++)if(c->dinamica[i])zn[i]=hold[i];
        if(ks_proyectar_medidas(c,zn)) {
            rc=-1;
            break;
        }
        if(!nl) {
            memcpy(z,zn,(size_t)n*sizeof(double));
            break;
        }
        {
            for(i=0;i<n;i++)nr[i]=zn[i]-z[i];
            double alpha=ks_amortiguar_union(c,z,nr);
            for(i=0;i<n;i++) {
                double dz=alpha*(zn[i]-z[i]);
                z[i]+=dz;
            }
            c->estad.iteraciones_newton++;
            c->ultimo_residuo=residuo_inicial(c,t,e,k,b,z,rhs+n,nr,jac);
            if(c->ultimo_residuo<1e-11)break;
        }
    }
    if(nl&&it==maximo)rc=-4;
    if(rc)memcpy(z,hold,(size_t)n*sizeof(double));
    return rc?diagnostico(c,"Inicialización/reinicio inconsistente: isla, corte L/I, lazo ideal o Newton sin convergencia"):0;
}
/* §I.6 / §I.9 y §II.4.3: respaldo gmin sobre las uniones, no sobre
 * nodos físicos. Mantiene IC y tiempo; no confirma eventos. Cada etapa termina
 * con el mismo residual escalado <1e-11. La última etapa exige gmin=0. */
int ks_consistente(ks_circuito *c,double t,int lado,double *z) {
    int rc=consistente_directo(c,t,lado,z),i,etapa;
    double *original;char causa[2048];
    if(!rc||!c->nshockley||!c->newton_limites[3])return rc;
    original=malloc((size_t)c->n*sizeof(double));
    if(!original)return ks_error(c,"Sin memoria de continuación Shockley");
    memcpy(original,z,(size_t)c->n*sizeof(double));memcpy(causa,c->error,sizeof(causa));
    c->en_homotopia=1;
    for(etapa=0;etapa<14;etapa++) {
        c->gmin_homotopia=etapa==13?0:pow(10.0,-etapa);
        c->nr_valido=0;
        for(i=0;i<c->ncache;i++)c->cache[i].valido=0;
        c->etapas_homotopia++;
        if(consistente_directo(c,t,lado,z))break;
    }
    c->en_homotopia=0;c->gmin_homotopia=0;c->nr_valido=0;
    if(etapa==14&&c->ultimo_residuo<1e-11){c->error[0]=0;free(original);return 0;}
    memcpy(z,original,(size_t)c->n*sizeof(double));free(original);
    c->ultimo_residuo=INFINITY;
    for(i=0;i<c->ncache;i++)c->cache[i].valido=0;
    return ks_error(c,"%.1700s; continuación Shockley falló en etapa %d; gmin final=0",causa,etapa);
}
static double residual(ks_circuito *c,double t,const double *a,const double *rhs,const double *z,double *r,double *jac) {
    int i,j,n=c->n;
    double norm=0;
    ks_no_lineal(c,t,z,r,jac);
    size_t pos=0;
    for(i=0;i<n;i++) {
        double esc=MAXIMO(1e-3,fabs(rhs[i]));
        while(pos<c->n_pos_lineales&&c->pos_lineales[pos]/(size_t)n==(size_t)i) {
            size_t q=c->pos_lineales[pos++];j=(int)(q%n);
            r[i]+=a[q]*z[j];esc+=fabs(a[q])*MAXIMO(1e-3,fabs(z[j]));
        }
        r[i]-=rhs[i];
        if(!isfinite(r[i])||!isfinite(esc))return INFINITY;
        norm=MAXIMO(norm,fabs(r[i])/esc);
    }
    return norm;
}
/* §I.7–I.9: trapezoidal sólo en filas diferenciales; restricciones en t1
 * se resuelven directamente. Todo historial proviene del estado confirmado. */
int ks_paso(ks_circuito *c,double t,const double *z,double fin,int metodo,int lado,double *out) {
    c->rendimiento[0]++;
    int n=c->n,i,j,it,rc=0,nl=ks_es_no_lineal(c);
    size_t n2=(size_t)n*n;
    double h=fin-t;
    double alpha=(metodo?1:2)/h;
    double *buf=c->w_paso.datos;
    double *e,*k,*a,*jac,*b,*b0,*rhs,*nr,*r,*delta,*trial,*rt;
    Lineal *local=&c->w_paso.lu;
    if(!buf)return ks_error(c,"Sin memoria en paso");
    a=buf;
    jac=a+n2;
    b=jac+n2;
    b0=b+n;
    rhs=b0+n;
    nr=rhs+n;
    r=nr+n;
    delta=r+n;
    trial=delta+n;
    rt=trial+n;
    if(ks_matrices(c,t,1,&e,&k,b0))return -1;
    if(nl)ks_no_lineal(c,t,z,nr,NULL);else memset(nr,0,(size_t)n*sizeof(double));
    if(ks_matrices(c,fin,lado,&e,&k,b))return -1;
    for(i=0;i<n;i++)rhs[i]=b[i];
    for(size_t p=0;p<c->n_pos_lineales;p++) {
        size_t q=c->pos_lineales[p];i=(int)(q/n);j=(int)(q%n);
        a[q]=alpha*e[q]+k[q];
        if(c->dinamica[i])rhs[i]+=alpha*e[q]*z[j]-(metodo?0:k[q]*z[j]);
    }
    for(i=0;i<n;i++)if(c->dinamica[i]&&!metodo)rhs[i]+=b0[i]-nr[i];
    if(!nl) {
        Cache *ca=NULL;
        uint64_t key=ks_firma_lineal(c);
        for(i=0;i<c->ncache;i++)if(c->cache[i].valido&&c->cache[i].clave==key&&c->cache[i].h==h&&c->cache[i].metodo==metodo) {
            int igual=1,l;
            for(l=0;l<c->nc;l++)if(c->cache[i].modos[l]!=ks_modo_matriz(&c->comp[l]))igual=0;
            if(!igual)continue;
            ca=&c->cache[i];
            c->estad.aciertos_cache++;
            break;
        }
        if(!ca) {
            if(c->ncache) {
                int lru=0;
                for(i=0;i<c->ncache;i++)if(!c->cache[i].valido) {
                    lru=i;
                    break;
                }
                else if(c->cache[i].uso<c->cache[lru].uso)lru=i;
                ca=&c->cache[lru];
                ca->clave=key;
                ca->h=h;
                ca->metodo=metodo;
                ca->valido=0;
                for(i=0;i<c->nc;i++)ca->modos[i]=ks_modo_matriz(&c->comp[i]);
                if(ks_factorizar(c,&ca->sistema,a,n))rc=-1;
                else ca->valido=1;
            }
            else if(ks_factorizar(c,local,a,n))rc=-1;
        }
        if(!rc) {
            memcpy(out,rhs,(size_t)n*sizeof(double));
            ks_lu_densa.resolver(ca?&ca->sistema:local,out,n);
            if(ca)ca->uso=++c->uso;
        }
    }
    else {
        uint64_t clave=firma(c);double norma_anterior=INFINITY,norma_guardada=0;int residuo_guardado=0;
        int igual=c->nr_valido&&c->nr_firma==clave&&fabs(c->nr_h-h)<=1e-10*MAXIMO(c->nr_h,h)&&c->nr_metodo==metodo;
        if(igual)for(i=0;i<c->nc;i++)if(c->w_paso.indices[i]!=c->comp[i].modo)igual=0;
        if(!igual)c->nr_valido=0;
        memcpy(out,z,(size_t)n*sizeof(double));
        for(it=0;it<c->newton_limites[0];it++) {
            /* §I.9: el candidato aceptado es exactamente el del residual rt.
             * Reutilizarlo evita evaluar N y A*z dos veces en el mismo punto. */
            double norm=residuo_guardado?norma_guardada:residual(c,fin,a,rhs,out,r,NULL),lambda=1,norma_trial=INFINITY;
            residuo_guardado=0;
            int refrescar=c->newton_sin_reuso||!c->nr_valido||(isfinite(norma_anterior)&&norm>.3*norma_anterior);
            c->estad.iteraciones_newton++;
            if(norm<1e-11){c->ultimo_residuo=norm;break;}
            if(refrescar) {
                (void)residual(c,fin,a,rhs,out,r,jac);
                for(size_t p=0;p<c->n_pos_lineales;p++){size_t q=c->pos_lineales[p];jac[q]+=a[q];}
                c->nr_valido=0;c->rendimiento[5]++;
                if(ks_factorizar(c,local,jac,n)){rc=-1;break;}
                c->nr_valido=1;c->nr_h=h;c->nr_metodo=metodo;c->nr_firma=clave;
                for(i=0;i<c->nc;i++)c->w_paso.indices[i]=c->comp[i].modo;
            }else c->reusos_newton++;
            for(i=0;i<n;i++)delta[i]=-r[i];
            ks_lu_densa.resolver(local,delta,n);
            lambda=ks_amortiguar_union(c,out,delta);
            do {
                for(i=0;i<n;i++)trial[i]=out[i]+lambda*delta[i];
                if(ks_proyectar_medidas(c,trial)){rc=-1;break;}
                norma_trial=residual(c,fin,a,rhs,trial,rt,NULL);
                if(norma_trial<norm*(1-1e-4*lambda))break;
                lambda*=.5;
            }while(lambda>1e-8);
            if(rc)break;
            if(lambda<=1e-8) {
                if(!refrescar){c->nr_valido=0;norma_anterior=INFINITY;continue;}
                rc=-1;break;
            }
            memcpy(out,trial,(size_t)n*sizeof(double));norma_anterior=norm;
            memcpy(r,rt,(size_t)n*sizeof(double));norma_guardada=norma_trial;residuo_guardado=1;
        }
        if(it==c->newton_limites[0])rc=-1;
    }
    for(i=0;i<n;i++)if(!isfinite(out[i]))rc=-1;

    if(rc)c->nr_valido=0;
    return rc;
}

/* I2 de revisión fase 2: se contabiliza el trabajo realmente ejecutado. */
int ks_factorizar(ks_circuito *c,Lineal *s,const double *a,int n) {
    c->rendimiento[1]++;c->estad.factorizaciones++;
    return ks_lu_densa.factorizar(s,a,n);
}
int ks_rango(ks_circuito *c,double *a,double *b,int n,int requeridas,double tol) {
    /* §I.6: mismo pivoteo/precisión extendida, factores por modo también
     * para restricciones derivadas de índice 2. No se regulariza el corte. */
    if(c->iniciado&&!ks_es_no_lineal(c)&&c->ncache) {
        uint64_t key=ks_firma_lineal(c);Cache *ca=NULL;int i,j,metodo=n==c->n?3:4;
        for(i=0;i<c->ncache;i++)if(c->cache[i].valido&&c->cache[i].metodo==metodo&&c->cache[i].clave==key) {
            int igual=1;for(j=0;j<c->nc;j++)if(c->cache[i].modos[j]!=ks_modo_matriz(&c->comp[j]))igual=0;
            if(igual){ca=&c->cache[i];break;}
        }
        if(!ca) {
            int lru=0;for(i=0;i<c->ncache;i++)if(!c->cache[i].valido){lru=i;break;}
            else if(c->cache[i].uso<c->cache[lru].uso)lru=i;
            ca=&c->cache[lru];ca->valido=0;
            c->rendimiento[2]++;c->estad.factorizaciones++;
            if(ks_rango_factorizar(&ca->rango,a,n,requeridas,tol)==-1)return -1;
            ca->clave=key;ca->metodo=metodo;ca->h=0;ca->valido=1;
            for(i=0;i<c->nc;i++)ca->modos[i]=ks_modo_matriz(&c->comp[i]);
        }else if(!ca->rango.estado)c->estad.aciertos_cache++;
        ca->uso=++c->uso;return ks_rango_resolver(&ca->rango,b);
    }
    c->rendimiento[2]++;c->estad.factorizaciones++;
    return ks_resolver_rango(a,b,n,requeridas,tol);
}
