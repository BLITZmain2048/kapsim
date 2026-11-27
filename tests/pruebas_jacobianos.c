#include "interno.h"
/* §III.12: contraste independiente del ensamblado completo N y dN/dz. */ int main(void) {
    /* §II.4.3: pnjlim permite abandonar inversa profunda sin 160/4000 pasos.
     * No limita correcciones locales ya pequeñas ni cambia puntos convergidos. */
    double vt=.0388,limitado=ks_pnjlim(600,-600,.0388,1e-12);
    if(!(limitado>0&&limitado<1)||ks_pnjlim(.75,.749,vt,1e-12)!=.75||
       ks_pnjlim(.2,-600,vt,1e-12)!=.2||ks_pnjlim(-600,-300,vt,1e-12)!=-600)return 2;
    ks_circuito *c=ks_crear();
    ks_maquina_config m;
    ks_config q;
    int g,ref,ns[5],i,j,n,id;
    double *buf,*r,*J,*mas,*menos,error=0;
    g=ks_nodo(c,"g",0,1);
    ref=ks_nodo(c,"ref",1,1);
    ns[0]=ks_nodo(c,"a",0,0);
    ns[1]=ks_nodo(c,"b",0,0);
    ns[2]=ks_nodo(c,"c",0,0);
    ns[3]=ks_nodo(c,"w",1,0);
    ns[4]=ref;
    for(i=0;i<3;i++) {
        ks_configurar(&q,KS_R);
        q.nodos[0]=ns[i];
        q.nodos[1]=g;
        q.p[0]=1;
        ks_agregar(c,i==0?"Ra":i==1?"Rb":"Rc",&q);
    }
    ks_configurar(&q,KS_INERCIA);
    q.nodos[0]=ns[3];
    q.nodos[1]=ref;
    q.p[0]=1;
    ks_agregar(c,"J",&q);
    ks_maquina_defecto(&m,KS_PMSM);
    m.Ld=.005;
    m.Lq=.008;
    id=ks_agregar_maquina(c,"M",ns,5,&m);
    if(id<0||ks_compilar(c)) {
        fprintf(stderr,"%s\n",ks_ultimo_error(c));
        return 1;
    }
    n=c->n;
    buf=calloc((size_t)n*n+3*(size_t)n,sizeof(double));
    if(!buf)return 1;
    J=buf;
    r=J+(size_t)n*n;
    mas=r+n;
    menos=mas+n;
    for(i=0;i<n;i++)c->z[i]=.12+.03*i;
    ks_no_lineal(c,0,c->z,r,J);
    for(j=0;j<n;j++) {
        double x=c->z[j],h=1e-6*(1+fabs(x));
        memset(mas,0,(size_t)n*sizeof(double));
        memset(menos,0,(size_t)n*sizeof(double));
        c->z[j]=x+h;
        ks_no_lineal(c,0,c->z,mas,NULL);
        c->z[j]=x-h;
        ks_no_lineal(c,0,c->z,menos,NULL);
        c->z[j]=x;
        for(i=0;i<n;i++) {
            double fd=(mas[i]-menos[i])/(2*h),e=fabs(fd-J[i*n+j])/MAXIMO(1,fabs(fd));
            if(e>error) {
                error=e;
                if(e>1e-7)fprintf(stderr,"Jacobiano fila %d col %d: AD %.12g, FD %.12g\n",i,j,J[i*n+j],fd);
            }
        }
    }
    printf("Error máximo jacobiano PMSM: %.12g\n",error);
    free(buf);
    ks_destruir(c);
    return error>1e-7;
}
