"""Tests de T14 (datos del modelo v2). No descargan nada."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import t14_datos_v2 as t  # noqa: E402


@pytest.mark.parametrize("etiqueta, si", [
    ("Fins a  30 m2  ", True), ("Fins a 30 m2", True), ("Fins a  30 m²", True), ("31-60 m2", True),
    ("31- 60 m2", True), ("31-60 m²", True), ("61-90 m2", False), ("61- 90 m2", False), ("Més de 250 m2", False)])
def test_viviendas_pequeñas(etiqueta, si):
    assert t.es_pequeña(etiqueta) is si


@pytest.mark.parametrize("etiqueta, si", [
    ("Abans de 1901", False), ("Abans del 1901", False), ("<1901", False), ("1991-2000", False),
    ("1991 - 2000", False), ("2001-2004", True), ("A partir 2004", True), ("A partir del 2016", True),
    ("2006 - 2010", True), ("2021-2030", True), ("No consta", False)])
def test_construidas_desde_2001(etiqueta, si):
    assert t.es_desde_2001(etiqueta) is si


def test_cadastre_por_barrio_y_por_seccion():
    viejo = ("Any,Codi_Districte,Nom_Districte,Codi_Barri,Nom_Barri,Desc_superficie,Superficie_m2\n"
             "2009,1,CV,1,el Raval,31-60 m2,30\n2009,1,CV,1,el Raval,61-90 m2,60\n"
             "2009,1,CV,1,el Raval,No consta,500\n")
    nuevo = ("Any,Codi_districte,Nom_districte,Codi_barri,Nom_barri,Seccio_censal,Desc_sup,Nombre\n"
             "2018,1,CV,1,el Raval,1,31- 60 m2,10\n2018,1,CV,1,el Raval,2,31- 60 m2,20\n"
             "2018,1,CV,1,el Raval,2,61- 90 m2,60\n2018,9,X,99,fuera,2,61- 90 m2,60\n")
    for texto in (viejo, nuevo):
        assert t.cadastre(texto, t.es_pequeña) == {"01": pytest.approx(1 / 3)}


def test_poblacion_sin_valores_protegidos():
    texto = ("Data_Referencia,Codi_Barri,Valor,SEXE\n2020-01-01,1,100,1\n2020-01-01,1,120,2\n2020-01-01,1,..,1\n")
    assert t.poblacion(texto) == {"01": 220}


def test_locales_sin_actividad_en_cada_formato():
    assert t.sin_actividad("CBARRI,BCN1\n07,SERVEIS\n07,LOCAL BUIT\n", 2014) == {"07": 0.5}
    assert t.sin_actividad('Codi_Barri,N_SECTOR\n7,Altres\n7,"Sense informació"\n', 2016) == {"07": 0.5}
    assert t.sin_actividad("Codi_Barri,Nom_Sector_Activitat\n7,Comerç al detall /Engròs\n7,En reforma\n",
                           2022) == {"07": 0.5}


def test_confianza_solo_trimestres_completos():
    texto = "TIME_PERIOD,OBS_VALUE\n2020-01,1\n2020-02,2\n2020-03,6\n2020-04,5\n"
    assert t.confianza(texto) == {"2020-Q1": 3}


def test_historico():
    assert t.oferta('DTE,BARRIS,MITJANA\n1,"1. el Raval",3476\n10,"72. Sant Martí",\n') == {"01": 3476}
    assert t.oferta('Dte.,Barris,2015\nBARCELONA,,3.392\n1,"1. el Raval",2.775\n') == {"01": 2775}
    assert t.indice('Dte.,Barris,2011,2010,,\n1,"1. el Raval","72,7","80,3",,\n') == \
        {"01": {"2011": 72.7, "2010": 80.3}}


def test_municipios_del_formato_antiguo():
    hojas = {"Portada": lambda: [["Alella", 1, 2, 3, 4]],
             "Maresme": lambda: [["Maresme", 900, 90, 200, 2000], ["Alella*", 100, 90, 300, 3000],
                                 [None, "Calella", 50, 80, 160, 2000], ["Municipis < 5.000 hab", 5, 1, 1, 1],
                                 ["Repetit", 1, 2, 3, 4]],
             "Garraf": lambda: [["Repetit", 5, 6, 7, 8]]}
    out = t.municipios_antiguo(hojas)
    assert out == {"alella": [100, 90, 300, 3000], "calella": [50, 80, 160, 2000]}   # 'repetit' es ambiguo
