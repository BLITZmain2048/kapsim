"""Regresiones I1/M1/M2 de revisión fase 2 y contadores reales de fase 3."""
import math
import numpy as np
import pytest
from kapsim import Circuito
from kapsim.unidades import rpm_a_rad_s,rad_s_a_rpm,fase_pico,ke_desde_v_krpm,flujo_pmsm_desde_placa
from test_maquinas import base_maquina
from test_sincrona import parametros
from kapsim import opciones


@pytest.mark.parametrize('campo,valor',[
 ('pares_polos',4294967297),('pares_polos',True),('pares_polos',1.0),
 ('marco',4294967297),('forma',-4294967296),('neutro',4294967297),
 ('cero',False),('rotor_bobinado',1.0)])
def test_entero_abi_sin_truncamiento(campo,valor):
    with base_maquina() as c:
        with pytest.raises(ValueError,match='representable'):
            c.maquina('pmsm','M',['a','b','c','w','ref'],**{campo:valor})


def test_entero_numpy_representable():
    with base_maquina() as c:
        c.maquina('pmsm','M',['a','b','c','w','ref'],pares_polos=np.int64(3))


def test_conversion_extrema_representable_y_desbordamiento():
    assert math.isclose(rpm_a_rad_s(1e308),1e308*(2*math.pi/60),rel_tol=1e-15)
    assert math.isclose(fase_pico(1.5e308,'linea','rms'),1.5e308*math.sqrt(2/3),rel_tol=1e-15)
    assert math.isfinite(ke_desde_v_krpm(1.5e308,'fase','rms'))
    assert math.isfinite(flujo_pmsm_desde_placa(1.5e308,2,'fase','rms'))
    with pytest.raises(ValueError):rad_s_a_rpm(1e308)
    with pytest.raises(ValueError):fase_pico(1.5e308,'fase','rms')


def test_resistencia_nula_solo_ideal_explicito():
    with base_maquina() as c:
        with pytest.raises(ValueError,match='positiva'):
            c.maquina('dc_fija','rechazada',['a','g','w','ref'],R=0)
        c.agregar('V','V',('a','g'),[0]);c.agregar('R','Rb',('b','g'),[1]);c.agregar('R','Rc',('c','g'),[1])
        c.agregar('velocidad','bloqueo',('w','ref'),[0])
        M=c.maquina('dc_fija','M',['a','g','w','ref'],R=0,ideal=True,ic_abc=[1,0,0])
        r=c.simular(tiempo_final=.01,paso_max=.001,adaptativo=0)
        assert np.max(abs(M.leer(r,'ia')-1))<1e-12


def test_amortiguador_ideal_solo_explicito():
    L,R=parametros();R[2]=0
    for ideal in [False,True]:
        with base_maquina() as c:
            c.nodo('f')
            if not ideal:
                with pytest.raises(ValueError,match='Resistencia'):
                    c.maquina('sincrona','M',['a','b','c','f','g','w','ref'],inductancias=L,resistencias=R)
            else:c.maquina('sincrona','M',['a','b','c','f','g','w','ref'],inductancias=L,resistencias=R,ideal=True)


def test_contadores_incluyen_masa_y_rango():
    with Circuito() as c:
        c.nodo('g',referencia=True);c.nodo('a');c.nodo('b')
        c.agregar('V','V',('a','g'),[1]);c.agregar('R','R',('a','b'),[1]);c.agregar('C','C',('b','g'),[1])
        c.simular(tiempo_final=.1,paso_max=.001,adaptativo=0)
        s=c.estadisticas
        assert s['factorizaciones']==s['lu_reales']+s['rango']
        assert s['pruebas_masa']==1 and s['rango']>=1 and s['llamadas_paso']>=s['pasos_aceptados']


@pytest.mark.parametrize('campo,valor',[
 ('cache_max',2**32),('cache_max',True),('metodo',2),('adaptativo',False),
 ('pasos_max',2**32+100),('pasos_max',0),('cache_max',1.0)])
def test_opciones_enteras_antes_de_ctypes(campo,valor):
    with pytest.raises(ValueError,match='representable'):opciones(**{campo:valor})


def test_identificadores_y_presupuesto_no_se_truncan():
    with Circuito() as c:
        c.nodo('g',referencia=True);c.nodo('a')
        for invalido in [2**32+1,True,1.0]:
            with pytest.raises(ValueError,match='representable'):
                c.agregar('R','R',('a',invalido),[1])
            with pytest.raises(ValueError,match='representable'):
                c.limites_modos(invalido)
        c.agregar('R','R',('a',np.int64(0)),[1])


@pytest.mark.parametrize('cache',[0,8])
def test_respaldo_newton_tras_reiniciar(cache):
    with Circuito() as c:
        c.nodo('g',referencia=True);c.nodo('a');c.nodo('b')
        c.agregar('V','V',('a','g'),[.9]);c.agregar('R','R',('a','b'),[100])
        c.agregar('C','C',('b','g'),[1e-4]);c.agregar('shockley','D',('b','g'),[1e-12,.026,2])
        c.iniciar(tiempo_final=.03,paso_max=.0001,adaptativo=0,cache_max=cache)
        c.avanzar(.0123);estado=c.guardar();r1=c.avanzar(.03);s1=c.estadisticas
        c.iniciar(tiempo_final=.001,paso_max=.00002,adaptativo=0,cache_max=1)
        c.restaurar(estado);r2=c.avanzar(.03);s2=c.estadisticas
        assert np.array_equal(r1.datos,r2.datos)
        assert s1==s2
        estado.cerrar()
