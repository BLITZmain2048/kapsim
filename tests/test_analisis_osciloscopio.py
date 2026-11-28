"""Verificación analítica de medidas, agrupación, potencias y escalón."""
import numpy as np
import pytest

from kapsim import Resultado
from kapsim.analisis import comparar_ieee519, escalon, fft, frecuencia, medir, potencia, thd


def eje(ciclos=10, f0=50, pasos=1000):
    return np.linspace(0, ciclos/f0, ciclos*pasos+1)


def seno(t, f=50, fase=0):
    return np.sin(2*np.pi*f*t+fase)


def test_medidas_rampa_y_salto_con_dos_caras():
    t = [0, .5, .5, 1]
    y = [0, 1, 3, 4]
    m = medir(t, y, .25, .75)
    assert m['media'] == 2
    assert m['rms'] == pytest.approx(np.sqrt((.5**2+.5*1+1+3**2+3*3.5+3.5**2)/6))
    assert m['pico_a_pico'] == 3
    assert m['cresta'] == pytest.approx(3.5/m['rms'])
    assert m['rizado_pct'] == pytest.approx(50*np.sqrt(m['rms']**2-4))
    assert medir(t, y, 0, .5)['max'] == 1
    assert medir(t, y, .5, 1)['min'] == 3
    assert medir([0, 1], [0, 0])['cresta'] is None
    dc = medir([0,.5,1], [1e8+1,1e8-1,1e8+1])
    assert dc['rizado_pct'] == pytest.approx(1e-6/np.sqrt(3),abs=1e-14)
    with pytest.raises(ValueError,match='finitos'):
        medir(t,y,inicio=np.nan)


def test_frecuencia_histeresis_con_ruido_determinista():
    t = eje()
    y = seno(t) + .04*seno(t, 15670) + .01*np.random.default_rng(42).normal(size=len(t))
    assert frecuencia(t, y, histeresis=.18) == pytest.approx(50, rel=.003)
    assert frecuencia(t, np.ones_like(t)) is None
    assert frecuencia(t, seno(t), inicio=.115, fin=.134) is None


@pytest.mark.parametrize('ventana', ['rectangular', 'hann', 'flat-top'])
def test_thd_tdd_analiticos_y_resultado(ventana):
    t = eje()
    y = 1.5 + 2*seno(t) + .6*seno(t,150) + .8*seno(t,250)
    r = Resultado(datos=np.column_stack((t, y)), nombres=['t', 'i:L1'])
    a = r.thd('i:L1', f0=50, il=5, orden=40, ventana=ventana)
    assert a['thd_f'] == pytest.approx(50, abs=1e-11)
    assert a['rms'][[0,2,4]] == pytest.approx(np.array([2,.6,.8])/np.sqrt(2), abs=1e-12)
    assert a['pico'][[0,2,4]] == pytest.approx([2,.6,.8], abs=1e-12)
    assert a['tdd'] == pytest.approx(100/(5*np.sqrt(2)), abs=1e-11)
    assert a['thd_r'] == pytest.approx(100/np.sqrt(2*(1.5**2 + (2**2+.6**2+.8**2)/2)), rel=2e-5)


def test_fuga_de_ventana_no_sincronizada():
    t = np.arange(9311)/50000
    y = seno(t)
    coherente = thd(t, y, f0=50, orden=40)
    libre = thd(t, y, f0=50, orden=40, sincronizar=False)
    assert coherente['thd_f'] < 1e-9
    assert libre['thd_f'] > 3
    assert any('fuga' in a for a in libre['espectro']['advertencias'])
    assert coherente['espectro']['ciclos'] == 9
    assert fft(t, np.ones_like(t), f0=None)['rms'][0] == pytest.approx(1)


@pytest.mark.parametrize('f0,ciclos', [(50,10), (60,12)])
def test_iec_grupos_subgrupos_y_mitad_de_borde(f0,ciclos):
    t = eje(ciclos,f0)
    df = f0/ciclos
    y = 4*seno(t,f0) + 2*seno(t,2*f0) + .5*seno(t,2*f0-df)
    y += .75*seno(t,1.5*f0) + 1.25*seno(t,f0+df)
    a = thd(t, y, f0=f0, orden=50, agrupacion='subgrupo')
    g = a['iec']
    assert a['espectro']['resolucion_hz'] == pytest.approx(5)
    assert g['grupo_rms'][1] == pytest.approx(np.sqrt((2**2 + .5**2 + .5*.75**2)/2))
    assert g['subgrupo_rms'][1] == pytest.approx(np.hypot(2,.5)/np.sqrt(2))
    assert g['intergrupo_rms'][1] == pytest.approx(np.linalg.norm([.5,.75,1.25])/np.sqrt(2))
    assert g['intersubgrupo_rms'][1] == pytest.approx(.75/np.sqrt(2))
    assert a['pico'] is None
    completo = thd(t, y, f0=f0, orden=50, agrupacion='grupo', il=5)
    assert completo['tdd'] == pytest.approx(100*g['subgrupo_rms'][1]/5)
    with pytest.raises(ValueError, match='rectangular'):
        thd(t, y, f0=f0, agrupacion='subgrupo', ventana='hann')


def test_limites_ieee_editables_incluyen_paridad_y_bandas():
    t = eje()
    a = thd(t, seno(t)+.1*seno(t,150), f0=50, il=2, orden=4)
    v = dict(magnitud='tension', kv_max=1, orden_min=2, orden_max=50, limite_pct=8)
    i = dict(magnitud='corriente', isc_il_min=20, isc_il_max=50, kv_max=69,
             orden_min=2, orden_max=5, paridad='impar', limite_pct=4)
    v_res = comparar_ieee519(a, [i,v], nivel_kv=1, v_ref=1/np.sqrt(2))
    i_res = comparar_ieee519(a, [i,v], nivel_kv=13.2, relacion_isc_il=20)
    assert [x['estado'] for x in v_res] == ['cumple','no cumple','cumple']
    assert [x['estado'] for x in i_res] == ['sin evaluación','cumple','sin evaluación']
    assert i_res[1]['valor_pct'] == pytest.approx(5/np.sqrt(2))
    assert comparar_ieee519(a, [i], nivel_kv=13.2, relacion_isc_il=50)[1]['limite_pct'] is None
    assert comparar_ieee519(a, [v], nivel_kv=1, v_ref=1)[1]['estado'] == 'cumple'
    with pytest.raises(ValueError, match='superpuestas'):
        comparar_ieee519(a, [v,v], nivel_kv=1, v_ref=1)


@pytest.mark.parametrize('fase', [-.37,.82])
def test_potencia_monofasica_con_armonico(fase):
    t = eje(pasos=1600)
    v, i = 100*seno(t), 10*seno(t, fase=-fase)+3*seno(t,150)
    r = Resultado(datos=np.column_stack((t,v,i)), nombres=['t','v:p','i:L1'])
    p = r.potencia(('v:p','i:L1'),f0=50)
    assert p['P'] == pytest.approx(500*np.cos(fase), rel=3e-6)
    assert p['Q1'] == pytest.approx(500*np.sin(fase), rel=3e-6)
    assert p['S1'] == pytest.approx(500, rel=3e-6)
    assert p['FP_desplazamiento'] == pytest.approx(np.cos(fase), abs=1e-13)
    assert p['FP'] == pytest.approx(10*np.cos(fase)/np.hypot(10,3), rel=3e-6)
    assert p['D_I'] == pytest.approx(150, rel=3e-5)
    assert p['S_no_fundamental']**2 == pytest.approx(p['D_I']**2+p['D_V']**2+p['S_H']**2)
    assert p['N']**2 == pytest.approx(p['S']**2-p['P']**2)


def test_potencia_trifasica_con_neutro_y_dos_vatimetros():
    t = eje()
    fase = .65
    v = [230*np.sqrt(2)*seno(t, fase=x) for x in (0,-2*np.pi/3,2*np.pi/3)]
    i = [18*np.sqrt(2)*seno(t, fase=x-fase) for x in (0,-2*np.pi/3,2*np.pi/3)]
    tres = potencia(t,*zip(v,i),f0=50)
    dos = potencia(t,(v[0]-v[2],i[0]),(v[1]-v[2],i[1]),f0=50)
    for clave, esperado in [('S_e',3*230*18),('P',3*230*18*np.cos(fase)),('Q1',3*230*18*np.sin(fase))]:
        assert tres[clave] == pytest.approx(esperado, rel=8e-6)
        assert dos[clave] == pytest.approx(tres[clave], rel=1e-13)
    assert tres['FP_desplazamiento'] == pytest.approx(np.cos(fase))
    ic = [x+3*np.sqrt(2)*seno(t,150) for x in i]
    cuatro = potencia(t,*zip(v,ic),f0=50,conexion='4h')
    assert cuatro['I_e'] == pytest.approx(np.sqrt(18**2+4*3**2), rel=1e-5)
    assert cuatro['S_e'] == pytest.approx(3*230*np.sqrt(18**2+4*3**2), rel=1e-5)
    with pytest.raises(ValueError, match='suma de corrientes'):
        potencia(t,*zip(v,ic),f0=50)


def test_escalon_segundo_orden_y_banda_observada():
    amort, wn = .45, 25
    wd = wn*np.sqrt(1-amort**2)
    t = np.linspace(0,2,30001)
    y = 1-np.exp(-amort*wn*t)*(np.cos(wd*t)+amort*wn/wd*np.sin(wd*t))
    a = escalon(t, y, tiempo_escalon=0, final=1)
    assert a['sobrepaso_pct'] == pytest.approx(100*np.exp(-np.pi*amort/np.sqrt(1-amort**2)), abs=1e-5)
    assert a['subida_s'] == pytest.approx(a['t90_s']-a['t10_s'])
    assert 0 < a['t10_s'] < a['t90_s'] < a['establecimiento_s'] < 1
    b = escalon(t, 4-3*y, tiempo_escalon=0, final=1, banda_pct=5)
    assert b['sobrepaso_pct'] == pytest.approx(a['sobrepaso_pct'])
    assert b['establecimiento_s'] < a['establecimiento_s']
    assert escalon(t[:200], y[:200], tiempo_escalon=0, final=1)['establecimiento_s'] is None
