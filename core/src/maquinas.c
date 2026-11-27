#include "interno.h"
/* §III.2–III.12 y §VI.2. Descriptores EMT monolíticos, sin integración local.
 * Diferenciación automática direccional: el mismo residual proporciona su
 * jacobiano exacto por regla de la cadena, sin diferencias finitas ni estado
 * oculto. El contexto es inmutable y pertenece al circuito. */
typedef struct {
    double v,d;
}
Dual;
static Dual dc(double x) {
    Dual a= {
        x,0
    };
    return a;
}
static Dual suma(Dual a,Dual b) {
    Dual r= {
        a.v+b.v,a.d+b.d
    };
    return r;
}
static Dual resta(Dual a,Dual b) {
    Dual r= {
        a.v-b.v,a.d-b.d
    };
    return r;
}
static Dual producto(Dual a,Dual b) {
    Dual r= {
        a.v*b.v,a.d*b.v+a.v*b.d
    };
    return r;
}
static Dual escala(Dual a,double b) {
    Dual r= {
        a.v*b,a.d*b
    };
    return r;
}
static Dual seno(Dual a) {
    Dual r= {
        sin(a.v),cos(a.v)*a.d
    };
    return r;
}
static Dual coseno(Dual a) {
    Dual r= {
        cos(a.v),-sin(a.v)*a.d
    };
    return r;
}
static Dual absoluta(Dual a) {
    Dual r= {
        fabs(a.v),a.v>0?a.d:a.v<0?-a.d:0
    };
    return r;
}
static Dual tangente_h(Dual a) {
    double v=tanh(a.v);
    Dual r= {
        v,(1-v*v)*a.d
    };
    return r;
}
typedef struct {
    ks_maquina_config p;
    int n,np,nf,ni,flujo,corriente,theta,chi,salida;
    double *L,*R;
    Dual *trabajo;
    int carga;
    double k,epsilon;
}
Contexto;
static void transformar_d(const Dual abc[3],Dual angulo,Dual dq[3]) {
    int j;
    dq[0]=dq[1]=dq[2]=dc(0);
    for(j=0;j<3;j++) {
        Dual a=suma(angulo,dc((j==1?-2:j==2?2:0)*KS_PI_NUM/3));
        dq[0]=suma(dq[0],escala(producto(abc[j],coseno(a)),2./3));
        dq[1]=suma(dq[1],escala(producto(abc[j],seno(a)),-2./3));
        dq[2]=suma(dq[2],escala(abc[j],1./3));
    }
}
static void inversa_d(const Dual dq[3],Dual angulo,Dual abc[3]) {
    int j;
    for(j=0;j<2;j++) {
        Dual a=suma(angulo,dc(j==1?-2*KS_PI_NUM/3:0));
        abc[j]=suma(resta(producto(dq[0],coseno(a)),producto(dq[1],seno(a))),dq[2]);
    }
    /* §III.2: identidad de secuencia cero exacta también en aritmética finita.
     * Evita una corriente de modo común espuria en una estrella aislada. */
    abc[2]=resta(escala(dq[2],3),suma(abc[0],abc[1]));
}
/* §III.9: fcem trapezoidal continua, con derivadas laterales declaradas. */ static Dual trapezoide(Dual a) {
    double u=fmod(a.v,2*KS_PI_NUM),v,pendiente;
    if(u<0)u+=2*KS_PI_NUM;
    if(u<KS_PI_NUM/6) {
        v=6*u/KS_PI_NUM;
        pendiente=6/KS_PI_NUM;
    }
    else if(u<5*KS_PI_NUM/6) {
        v=1;
        pendiente=0;
    }
    else if(u<7*KS_PI_NUM/6) {
        v=6-6*u/KS_PI_NUM;
        pendiente=-6/KS_PI_NUM;
    }
    else if(u<11*KS_PI_NUM/6) {
        v=-1;
        pendiente=0;
    }
    else {
        v=6*u/KS_PI_NUM-12;
        pendiente=6/KS_PI_NUM;
    }
    {
        Dual r= {
            v,pendiente*a.d
        };
        return r;
    }
}
static void agregar(Dual *r,int i,Dual v) {
    r[i]=suma(r[i],v);
}
static void evaluar(const Contexto *c,const Dual *z,Dual *r) {
    const ks_maquina_config *p=&c->p;
    int j,k,t=p->tipo,fc=c->flujo,ic=c->corriente,sh=c->np-2;
    Dual w=resta(z[sh],z[sh+1]),te=dc(0),W=dc(0),P=dc(0);
    Dual theta=escala(z[c->theta],p->pares_polos),we=escala(w,p->pares_polos);
    Dual idq[3]= {
        dc(0),dc(0),dc(0)
    },ia[3]= {
        dc(0),dc(0),dc(0)
    };
    Dual vdq[3],u[3],pd=dc(0),pq=dc(0);
    memset(r,0,(size_t)c->n*sizeof(Dual));
    if(c->carga) {
        Dual par=c->carga==1?escala(producto(w,absoluta(w)),c->k):escala(tangente_h(escala(w,1/c->epsilon)),c->k);
        agregar(r,0,par);
        agregar(r,1,escala(par,-1));
        return;
    }
    agregar(r,c->theta,escala(w,-1));
    if(t==KS_DC_FIJA||t==KS_DC_CAMPO) {
        /* §III.5: una sola constante SI garantiza ke=kt. Campo energético real. */ Dual i=z[ic],ke=t==KS_DC_FIJA?dc(p->psi_m):escala(z[ic+1],p->Laf);
        ia[0]=idq[0]=i;
        te=producto(ke,i);
        agregar(r,0,i);
        agregar(r,1,escala(i,-1));
        r[ic]=resta(suma(escala(i,p->R),producto(ke,w)),resta(z[0],z[1]));
        W=escala(producto(i,i),.5*p->Ld);
        P=escala(producto(i,i),p->R);
        pd=ke;
        if(t==KS_DC_CAMPO) {
            Dual f=z[ic+1];
            agregar(r,2,f);
            agregar(r,3,escala(f,-1));
            r[ic+1]=resta(escala(f,p->Rf),resta(z[2],z[3]));
            W=suma(W,escala(producto(f,f),.5*p->Lf));
            P=suma(P,escala(producto(f,f),p->Rf));
        }
    }
    else if(t==KS_BLDC) {
        /* §III.9: neutro flotante incluye la suma de fcem; par finito en reposo. */ Dual ke[3],vn=dc(0);
        for(j=0;j<3;j++) {
            Dual a=suma(theta,dc((j==1?-2:j==2?2:0)*KS_PI_NUM/3));
            ke[j]=escala(p->forma?seno(a):trapezoide(a),-p->psi_m);
            vn=suma(vn,escala(resta(z[j],producto(ke[j],w)),1./3));
        }
        if(p->neutro)vn=z[3];
        for(j=0;j<3;j++) {
            ia[j]=z[ic+j];
            agregar(r,j,ia[j]);
            r[ic+j]=resta(suma(escala(ia[j],p->R),producto(ke[j],w)),resta(z[j],vn));
            W=suma(W,escala(producto(ia[j],ia[j]),.5*p->Ld));
            P=suma(P,escala(producto(ia[j],ia[j]),p->R));
            te=suma(te,producto(ke[j],ia[j]));
        }
        if(!p->neutro)r[ic+2]=suma(suma(ia[0],ia[1]),ia[2]);
        else agregar(r,3,escala(suma(suma(ia[0],ia[1]),ia[2]),-1));
        transformar_d(ia,theta,idq);
    }
    else {
        Dual marco=theta,wk=we;
        for(j=0;j<3;j++)u[j]=p->neutro&&t==KS_PMSM?resta(z[j],z[3]):z[j];
        if(t==KS_INDUCCION) {
            marco=p->marco==0?dc(0):p->marco==1?theta:z[c->chi];
            wk=p->marco==0?dc(0):p->marco==1?we:dc(p->omega_marco);
            if(p->marco==2)r[c->chi]=dc(-p->omega_marco);
        }
        transformar_d(u,marco,vdq);
        idq[0]=z[ic];
        idq[1]=z[ic+1];
        idq[2]=t==KS_PMSM?z[ic+2]:dc(0);
        inversa_d(idq,marco,ia);
        for(j=0;j<3;j++)agregar(r,j,ia[j]);
        pd=t==KS_PMSM?suma(z[fc],dc(p->psi_m)):z[fc];
        pq=z[fc+1];
        r[fc]=resta(resta(escala(idq[0],p->R),vdq[0]),producto(wk,pq));
        r[fc+1]=suma(resta(escala(idq[1],p->R),vdq[1]),producto(wk,pd));
        te=escala(resta(producto(pd,idq[1]),producto(pq,idq[0])),1.5*p->pares_polos);
        if(t==KS_PMSM) {
            /* §III.6: Ld != Lq; secuencia cero opcional y estrella accesible/aislada. */ r[ic]=resta(z[fc],escala(idq[0],p->Ld));
            r[ic+1]=resta(pq,escala(idq[1],p->Lq));
            r[ic+2]=resta(z[fc+2],escala(idq[2],p->L0));
            r[fc+2]=p->neutro&&p->cero?resta(escala(idq[2],p->R),vdq[2]):z[fc+2];
            if(p->neutro)agregar(r,3,escala(idq[2],-3));
            W=suma(escala(producto(idq[0],idq[0]),.75*p->Ld),escala(producto(idq[1],idq[1]),.75*p->Lq));
            W=suma(W,escala(producto(idq[2],idq[2]),1.5*p->L0));
            P=escala(suma(escala(suma(producto(idq[0],idq[0]),producto(idq[1],idq[1])),1.5),escala(producto(idq[2],idq[2]),3)),p->R);
        }
        else if(t==KS_INDUCCION) {
            /* §III.7: flujos en marco arbitrario, rotor referido al estator. */ Dual ir[3]= {
                z[ic+2],z[ic+3],dc(0)
            },vr[3]= {
                dc(0),dc(0),dc(0)
            },ar[3],rel=resta(marco,theta),sl=resta(wk,we);
            r[ic]=resta(pd,suma(escala(idq[0],p->Ld),escala(ir[0],p->Lm)));
            r[ic+1]=resta(pq,suma(escala(idq[1],p->Ld),escala(ir[1],p->Lm)));
            r[ic+2]=resta(z[fc+2],suma(escala(idq[0],p->Lm),escala(ir[0],p->Lr)));
            r[ic+3]=resta(z[fc+3],suma(escala(idq[1],p->Lm),escala(ir[1],p->Lr)));
            if(p->rotor_bobinado) {
                transformar_d(z+3,rel,vr);
                inversa_d(ir,rel,ar);
                for(j=0;j<3;j++)agregar(r,3+j,ar[j]);
            }
            r[fc+2]=resta(resta(escala(ir[0],p->Rr),vr[0]),producto(sl,z[fc+3]));
            r[fc+3]=suma(resta(escala(ir[1],p->Rr),vr[1]),producto(sl,z[fc+2]));
            W=escala(suma(suma(producto(pd,idq[0]),producto(pq,idq[1])),suma(producto(z[fc+2],ir[0]),producto(z[fc+3],ir[1]))),.75);
            P=escala(suma(escala(suma(producto(idq[0],idq[0]),producto(idq[1],idq[1])),p->R),escala(suma(producto(ir[0],ir[0]),producto(ir[1],ir[1])),p->Rr)),1.5);
        }
        else {
            /* §III.8.1: devanados físicos de rotor; reciprocidad ponderada G L. */ for(j=0;j<c->ni;j++) {
                Dual relacion=z[fc+j];
                for(k=0;k<c->ni;k++)relacion=resta(relacion,escala(z[ic+k],c->L[j*c->ni+k]));
                r[ic+j]=relacion;
                if(j>=2)r[fc+j]=resta(escala(z[ic+j],c->R[j]),j==2?resta(z[3],z[4]):dc(0));
                W=suma(W,escala(producto(z[fc+j],z[ic+j]),j<2?.75:.5));
                P=suma(P,escala(producto(z[ic+j],z[ic+j]),c->R[j]*(j<2?1.5:1)));
            }
            agregar(r,3,z[ic+2]);
            agregar(r,4,escala(z[ic+2],-1));
        }
    }
    agregar(r,sh,escala(te,-1));
    agregar(r,sh+1,te);
    {
        Dual salidas[12]= {
            te,w,theta,idq[0],idq[1],ia[0],ia[1],ia[2],W,P,pd,pq
        };
        for(j=0;j<12;j++)r[c->salida+j]=resta(z[c->salida+j],salidas[j]);
    }
}
static void residual_maquina(double t,const double *z,double *r,double *jac,const void *contexto) {
    const Contexto *c=contexto;
    Dual *mem=c->trabajo,*x,*y;
    int i,j;
    (void)t;
    if(!mem) {
        r[0]=NAN;
        return;
    }
    x=mem;
    y=x+c->n;
    for(i=0;i<c->n;i++)x[i]=dc(z[i]);
    evaluar(c,x,y);
    for(i=0;i<c->n;i++)r[i]+=y[i].v;
    if(jac)for(j=0;j<(c->carga?c->n:c->salida);j++) {
        x[j].d=1;
        evaluar(c,x,y);
        x[j].d=0;
        for(i=0;i<c->n;i++)jac[(size_t)i*c->n+j]+=y[i].d;
    }
    if(jac&&!c->carga)for(j=c->salida;j<c->n;j++)jac[(size_t)j*c->n+j]+=1;
}
/* §III.12: retracción algebraica de observadores al generar un candidato
 * Newton. No cambia ningún estado físico, reloj, modo ni circuito confirmado.
 * Evita que W~i², con pendiente inicial cero, bloquee la búsqueda de paso.
 * Se conserva el sistema implícito completo, incluidos los lazos de control
 * que utilicen estas medidas; sólo se satisfacen exactamente sus identidades. */
int ks_proyectar_medidas(ks_circuito *c,double *z) {
    int id,j;
    /* Restricciones lineales de almacenamiento respecto de una referencia:
     * se satisfacen exactamente, sin cambiar ninguna variable diferencial. */
    for(id=0;id<c->nc;id++) {
        Componente *m=&c->comp[id];
        if(m->cfg.tipo==KS_C||m->cfg.tipo==KS_INERCIA) {
            int a=c->nodos[m->cfg.nodos[0]].z,b=c->nodos[m->cfg.nodos[1]].z;
            if(a>=0&&b<0)z[a]=z[m->estado];
            else if(a<0&&b>=0)z[b]=-z[m->estado];
        }
    }
    for(id=0;id<c->nc;id++) {
        ModeloExterno *ext=c->comp[id].externo;
        const Contexto *ctx;
        Dual *buf,*x,*r;
        if(!ext||ext->base_sensores<0||!ext->propiedad)continue;
        ctx=ext->propiedad;
        buf=ctx->trabajo+2*ctx->n;
        if(!buf)return ks_error(c,"Sin memoria al proyectar observadores");
        x=buf;
        r=x+ctx->n;
        for(j=0;j<ctx->n;j++)x[j]=dc(ext->mapa[j]<0?0:z[ext->mapa[j]]);
        evaluar(ctx,x,r);
        for(j=ctx->salida;j<ctx->n;j++)z[ext->mapa[j]]-=r[j].v;
    }
    for(id=0;id<c->nc;id++)if(c->comp[id].cfg.tipo==KS_SENSOR_MAQUINA) {
        Componente *m=&c->comp[id],*origen=&c->comp[(int)m->cfg.p[1]];
        z[m->salida]=z[origen->estado+origen->externo->base_sensores+(int)m->cfg.p[0]];
    }
    /* Eliminación algebraica exacta de funciones del DAG en el candidato.
     * Se mantiene su jacobiano global y cualquier realimentación física.
     * Las retenciones ya confirmadas no consultan relojes futuros. */
    for(int paso=0;paso<c->norden;paso++) {
        Componente *m=&c->comp[c->orden_senales[paso]];
        ks_config *q=&m->cfg;
        double u[4],v[3],ab[3],salida=0,angulo;
        int j,tipo=q->tipo,indice=(int)q->p[0],limitado;
        if(m->salida<0)continue;
        for(j=0;j<4;j++)u[j]=ks_senal(c,q->entradas[j],z);
        if((tipo>=KS_PI&&tipo<=KS_TIEMPO_MUERTO)||tipo==KS_PLL)salida=m->retenido;
        else if(tipo==KS_COMPARADOR||tipo==KS_HALL)salida=m->modo;
        else if(tipo==KS_GANANCIA)salida=q->p[0]*u[0];
        else if(tipo==KS_SUMA) {
            for(j=0;j<8;j++)salida+=q->p[j]*ks_senal(c,q->entradas[j],z);
        }
        else if(tipo==KS_PRODUCTO)salida=u[0]*u[1];
        else if(tipo==KS_SATURACION)salida=m->modo<0?q->p[0]:m->modo>0?q->p[1]:u[0];
        else if(tipo==KS_CLARKE)salida=ks_clarke(u,ab)?NAN:ab[indice];
        else if(tipo==KS_PARK||tipo==KS_INVERSA_PARK) {
            angulo=q->entradas[3]<0?q->p[1]:u[3];
            if(tipo==KS_PARK)salida=ks_park(u,angulo,v)?NAN:v[indice];
            else salida=ks_inversa_park(u,angulo,v)?NAN:v[indice];
        }
        else if(tipo==KS_MODULADOR_TRIFASICO) {
            double bus=q->entradas[3]<0?q->p[1]:u[3];
            salida=bus==0?.5:ks_modular_trifasico_saturado(u,bus,v,&limitado)?NAN:v[indice];
        }
        else continue;
        z[m->salida]=salida;
    }
    return 0;
}
void ks_maquina_defecto(ks_maquina_config *p,int tipo) {
    if(!p)return;
    memset(p,0,sizeof(*p));
    p->tamano=sizeof(*p);
    p->tipo=tipo;
    p->pares_polos=2;
    p->R=p->Rr=.5;
    p->Ld=p->Lq=p->L0=.01;
    p->psi_m=.1;
    p->Lm=.1;
    p->Lr=.11;
    p->Rf=10;
    p->Lf=1;
    p->Laf=.1;
    if(tipo==KS_INDUCCION)p->Ld=.11;
}
static int corriente_equilibrada(const double x[3]) {
    return fabs(x[0]+x[1]+x[2])<=1e-10*MAXIMO(1,MAXIMO(fabs(x[0]),MAXIMO(fabs(x[1]),fabs(x[2]))));
}
/* §III.8.1: Cholesky de G L. Escala relativa; no se sustituye L por (L+L^T)/2. */ static int matriz_pasiva(const double *L,int n) {
    double *a,esc=0;
    int i,j,k,rc=-1;
    a=calloc((size_t)n*n,sizeof(double));
    if(!a)return -1;
    for(i=0;i<n;i++)for(j=0;j<n;j++) {
        double v=(i<2?1.5:1)*L[i*n+j];
        if(!isfinite(v))goto fin;
        esc=MAXIMO(esc,fabs(v));
    }
    if(!esc)goto fin;
    for(i=0;i<n;i++)for(j=0;j<=i;j++) {
        double v=(i<2?1.5:1)*L[i*n+j];
        if(fabs(v-(j<2?1.5:1)*L[j*n+i])>1e-12*esc)goto fin;
        for(k=0;k<j;k++)v-=a[i*n+k]*a[j*n+k];
        if(i==j) {
            if(v<=1e-14*esc)goto fin;
            a[i*n+j]=sqrt(v);
        }
        else a[i*n+j]=v/a[j*n+j];
    }
    rc=0;
    fin:free(a);
    return rc;
}
static int construir_maquina(ks_circuito *c,const char *nombre,const int *nodos,int cantidad,const ks_maquina_config *p,int ideal) {
    Contexto *ctx;
    ks_modelo_dinamico m;
    int np,nf,ni,n,j,k,id,t,*dom=NULL,*dif=NULL;
    double *mem=NULL,*E,*K,*b,*iniciales,*x,dq[3],ab[3],dr[3],angulo;
    if(!c||!p||p->tamano!=sizeof(*p)||!nodos)return ks_error(c,"Configuración de máquina nula o incompatible");
    t=p->tipo;
    if(t<KS_DC_FIJA||t>KS_BLDC||p->pares_polos<1||p->marco<0||p->marco>2||p->forma<0||p->forma>1||p->neutro<0||p->neutro>1||p->cero<0||p->cero>1||p->rotor_bobinado<0||p->rotor_bobinado>1)return ks_error(c,"Opciones de máquina inválidas: %s",nombre?nombre:"");
    {
        const double v[]= {
            p->R,p->Ld,p->Lq,p->L0,p->psi_m,p->Rr,p->Lr,p->Lm,p->Rf,p->Lf,p->Laf,p->omega_marco,p->theta0,p->ic_abc[0],p->ic_abc[1],p->ic_abc[2],p->ic_rotor[0],p->ic_rotor[1],p->ic_rotor[2],p->ic_campo,p->ic_amortiguadores[0],p->ic_amortiguadores[1],p->ic_amortiguadores[2]
        };
        for(j=0;j<(int)(sizeof(v)/sizeof(v[0]));j++)if(!isfinite(v[j]))return ks_error(c,"Parámetro de máquina no finito");
    }
    if(p->R<0||p->Ld<=0||p->Rr<0||p->Rf<0||p->Lf<=0||p->Lq<=0||p->L0<=0)return ks_error(c,"R>=0 y L>0 requeridos");
    /* M2: pérdidas nulas requieren una elección ideal explícita. §III.5–8. */
    if(!ideal&&(p->R==0||(t==KS_INDUCCION&&p->Rr==0)||(t==KS_DC_CAMPO&&p->Rf==0)))return ks_error(c,"R debe ser positiva; use la opción ideal explícita");
    if(t==KS_INDUCCION&&(p->Lm<=0||p->Ld<=p->Lm||p->Lr<=p->Lm||p->Ld*p->Lr<=p->Lm*p->Lm))return ks_error(c,"Inductancias de inducción no pasivas: Ls,Lr>Lm>0");
    if(t==KS_SINCRONA) {
        if((p->orden!=5&&p->orden!=6)||!p->inductancias||!p->resistencias||matriz_pasiva(p->inductancias,p->orden))return ks_error(c,"Síncrona exige G*L simétrica definida positiva, orden 5 o 6");
        for(j=0;j<p->orden;j++)if(!isfinite(p->resistencias[j])||p->resistencias[j]<0||(!ideal&&p->resistencias[j]==0))return ks_error(c,"Resistencia de rotor/estator inválida");
        if(p->resistencias[0]!=p->resistencias[1]||p->resistencias[0]!=p->R)return ks_error(c,"Rs de ejes d y q debe coincidir con R");
    }
    np=t==KS_DC_FIJA?4:t==KS_DC_CAMPO?6:t==KS_SINCRONA?7:t==KS_INDUCCION?(p->rotor_bobinado?8:5):5+p->neutro;
    if(cantidad!=np)return ks_error(c,"Número de puertos incorrecto: %d, esperado %d",cantidad,np);
    if(t>=KS_PMSM&&!(t==KS_PMSM&&p->neutro&&p->cero)&&!(t==KS_BLDC&&p->neutro)&&!corriente_equilibrada(p->ic_abc))return ks_error(c,"IC abc incompatible con estrella aislada/sin secuencia cero");
    if(t==KS_INDUCCION&&!corriente_equilibrada(p->ic_rotor))return ks_error(c,"IC rotor abc no equilibrada");
    ni=t==KS_DC_FIJA?1:t==KS_DC_CAMPO?2:t==KS_PMSM||t==KS_BLDC?3:t==KS_INDUCCION?4:p->orden;
    nf=t==KS_DC_FIJA||t==KS_DC_CAMPO||t==KS_BLDC?0:ni;
    ctx=calloc(1,sizeof(*ctx)+(size_t)(ni*ni+ni)*sizeof(double)+4*(size_t)(np+nf+ni+1+12+(t==KS_INDUCCION&&p->marco==2))*sizeof(Dual));
    if(!ctx)return ks_error(c,"Sin memoria de máquina");
    ctx->p=*p;
    ctx->np=np;
    ctx->nf=nf;
    ctx->ni=ni;
    ctx->flujo=np;
    ctx->corriente=np+nf;
    ctx->theta=np+nf+ni;
    ctx->chi=ctx->theta+1;
    ctx->salida=ctx->chi+(t==KS_INDUCCION&&p->marco==2);
    ctx->n=n=ctx->salida+12;
    ctx->L=(double*)(ctx+1);
    ctx->R=ctx->L+ni*ni;
    ctx->trabajo=(Dual*)(ctx->R+ni);
    mem=calloc((size_t)2*n*n+2*n,sizeof(double));
    dom=calloc((size_t)np,sizeof(int));
    dif=calloc((size_t)(n-np),sizeof(int));
    if(!mem||!dom||!dif) {
        free(ctx);
        free(mem);
        free(dom);
        free(dif);
        return ks_error(c,"Sin memoria de descriptor de máquina");
    }
    E=mem;
    K=E+(size_t)n*n;
    b=K+(size_t)n*n;
    x=b+n;
    iniciales=x+np;
    dom[np-2]=dom[np-1]=KS_ROTACIONAL;
    for(j=0;j<nf;j++)if(!(t==KS_PMSM&&j==2&&!(p->neutro&&p->cero))) {
        E[(size_t)(np+j)*n+np+j]=1;
        dif[j]=1;
    }
    E[(size_t)ctx->theta*n+ctx->theta]=1;
    dif[ctx->theta-np]=1;
    x[ctx->theta]=p->theta0;
    if(t==KS_INDUCCION&&p->marco==2) {
        E[(size_t)ctx->chi*n+ctx->chi]=1;
        dif[ctx->chi-np]=1;
    }
    if(t==KS_DC_FIJA||t==KS_DC_CAMPO||t==KS_BLDC)for(j=0;j<ni;j++) {
        if(t==KS_BLDC&&!p->neutro&&j==2)continue;
        E[(size_t)(ctx->corriente+j)*n+ctx->corriente+j]=(t==KS_DC_CAMPO&&j==1)?p->Lf:p->Ld;
        dif[ctx->corriente+j-np]=1;
    }
    angulo=t==KS_INDUCCION?(p->marco==1?p->pares_polos*p->theta0:0):p->pares_polos*p->theta0;
    if(!isfinite(angulo)||ks_clarke(p->ic_abc,ab)||ks_park(ab,angulo,dq)||ks_clarke(p->ic_rotor,ab)||ks_park(ab,angulo-p->pares_polos*p->theta0,dr)) {
        free(ctx);
        free(mem);
        free(dom);
        free(dif);
        return ks_error(c,"Desbordamiento al convertir las IC de máquina");
    }
    for(j=0;j<ni;j++)x[ctx->corriente+j]=j<3?dq[j]:0;
    if(t==KS_DC_FIJA||t==KS_DC_CAMPO)x[ctx->corriente]=p->ic_abc[0];
    if(t==KS_DC_CAMPO)x[ctx->corriente+1]=p->ic_campo;
    if(t==KS_BLDC)for(j=0;j<3;j++)x[ctx->corriente+j]=p->ic_abc[j];
    if(t==KS_PMSM) {
        x[np]=p->Ld*dq[0];
        x[np+1]=p->Lq*dq[1];
        x[np+2]=p->L0*dq[2];
    }
    if(t==KS_INDUCCION) {
        x[ctx->corriente+2]=dr[0];
        x[ctx->corriente+3]=dr[1];
        for(j=0;j<2;j++) {
            x[np+j]=p->Ld*dq[j]+p->Lm*dr[j];
            x[np+2+j]=p->Lm*dq[j]+p->Lr*dr[j];
        }
    }
    if(t==KS_SINCRONA) {
        memcpy(ctx->L,p->inductancias,(size_t)ni*ni*sizeof(double));
        memcpy(ctx->R,p->resistencias,(size_t)ni*sizeof(double));
        x[ctx->corriente+2]=p->ic_campo;
        for(j=3;j<ni;j++)x[ctx->corriente+j]=p->ic_amortiguadores[j-3];
        for(j=0;j<ni;j++)for(k=0;k<ni;k++)x[np+j]+=ctx->L[j*ni+k]*x[ctx->corriente+k];
    }
    memset(&m,0,sizeof(m));
    m.tamano=sizeof(m);
    m.puertos=np;
    m.internas=n-np;
    m.dominios=dom;
    m.diferenciales=dif;
    m.iniciales=iniciales;
    m.E=E;
    m.K=K;
    m.b=b;
    m.no_lineal=residual_maquina;
    m.contexto=ctx;
    id=ks_agregar_modelo_dinamico(c,nombre,nodos,&m);
    if(id>=0) {
        c->comp[id].externo->propiedad=ctx;
        c->comp[id].externo->tipo_maquina=t;
        c->comp[id].externo->eventos_angulares=t==KS_BLDC&&!p->forma;
        c->comp[id].externo->base_sensores=ctx->salida-np;
    }
    else free(ctx);
    free(mem);
    free(dom);
    free(dif);
    return id;
}
int ks_sensor_maquina(ks_circuito *c,const char *nombre,int maquina,int canal) {
    ks_config q;
    ModeloExterno *m;
    if(!c||maquina<0||maquina>=c->nc||canal<0||canal>14)return ks_error(c,"Sensor de máquina inválido");
    m=c->comp[maquina].externo;
    if(!m||m->base_sensores<0||(canal>=12&&m->tipo_maquina!=KS_BLDC))return ks_error(c,"Canal no disponible en la máquina");
    ks_configurar(&q,canal>=12?KS_HALL:KS_SENSOR_MAQUINA);
    q.p[0]=canal;
    q.p[1]=maquina;
    return ks_agregar(c,nombre,&q);
}
int ks_carga_rotacional(ks_circuito *c,const char *nombre,int eje,int referencia,int tipo,double k,double epsilon) {
    Contexto *ctx;
    ks_modelo_dinamico m;
    int nodos[2]= {
        eje,referencia
    },dom[2]= {
        KS_ROTACIONAL,KS_ROTACIONAL
    },id;
    double cero[4]= {
        0,0,0,0
    },b[2]= {
        0,0
    };
    if(!c||tipo<0||tipo>1||!isfinite(k)||k<0||!isfinite(epsilon)||(tipo==1&&epsilon<=0))return ks_error(c,"Carga rotacional inválida");
    ctx=calloc(1,sizeof(*ctx)+8*sizeof(Dual));
    if(ctx)ctx->trabajo=(Dual*)(ctx+1);
    if(!ctx)return ks_error(c,"Sin memoria");
    ctx->n=ctx->np=2;
    ctx->carga=tipo+1;
    ctx->k=k;
    ctx->epsilon=epsilon;
    memset(&m,0,sizeof(m));
    m.tamano=sizeof(m);
    m.puertos=2;
    m.dominios=dom;
    m.E=m.K=cero;
    m.b=b;
    m.no_lineal=residual_maquina;
    m.contexto=ctx;
    id=ks_agregar_modelo_dinamico(c,nombre,nodos,&m);
    if(id>=0)c->comp[id].externo->propiedad=ctx;
    else free(ctx);
    return id;
}
int ks_reductor(ks_circuito *c,const char *nombre,const int nodos[4],double g) {
    /* §III.4: w1=g*w2, g*T1+T2=0; potencia exactamente conservada. */ ks_modelo_dinamico m;
    int dom[4]= {
        1,1,1,1
    },dif[2]= {
        0,0
    };
    double E[36]= {
        0
    },K[36]= {
        0
    },b[6]= {
        0
    },ic[2]= {
        0
    };
    if(!c||!nodos||!isfinite(g)||g<=0)return ks_error(c,"Relación de reductor inválida");
    K[4]=1;
    K[6+4]=-1;
    K[12+5]=1;
    K[18+5]=-1;
    K[24]=1;
    K[25]=-1;
    K[26]=-g;
    K[27]=g;
    K[30+4]=g;
    K[30+5]=1;
    memset(&m,0,sizeof(m));
    m.tamano=sizeof(m);
    m.puertos=4;
    m.internas=2;
    m.dominios=dom;
    m.diferenciales=dif;
    m.iniciales=ic;
    m.E=E;
    m.K=K;
    m.b=b;
    return ks_agregar_modelo_dinamico(c,nombre,nodos,&m);
}

int ks_agregar_maquina(ks_circuito *c,const char *nombre,const int *nodos,int cantidad,const ks_maquina_config *p) {
    return construir_maquina(c,nombre,nodos,cantidad,p,0);
}
int ks_agregar_maquina_ideal(ks_circuito *c,const char *nombre,const int *nodos,int cantidad,const ks_maquina_config *p) {
    return construir_maquina(c,nombre,nodos,cantidad,p,1);
}

/* §III.9 / I.10: no avanzar más de 15 grados eléctricos antes de volver a
 * inspeccionar Hall y los quiebres de fcem. El sensor expresa rad eléctricos. */
double ks_limite_superficies(ks_circuito *c,const double *z) {
    double h=c->limite_periodico;int i;
    for(i=0;i<c->nc;i++)if(c->comp[i].externo&&c->comp[i].externo->eventos_angulares) {
        Componente *m=&c->comp[i];const Contexto *ctx=m->externo->propiedad;
        int a=c->nodos[m->externo->nodos[ctx->np-2]].z,b=c->nodos[m->externo->nodos[ctx->np-1]].z;
        double w=fabs((a<0?0:z[a])-(b<0?0:z[b]))*ctx->p.pares_polos;
        if(w>0)h=MINIMO(h,KS_PI_NUM/(12*w));
    }
    return h;
}
