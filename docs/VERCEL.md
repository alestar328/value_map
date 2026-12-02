# Enseñar Value Map en Vercel (2026-11-30)

**Decidido por el usuario (2026-12-01): sin verificación de Vercel**, porque molesta en las
pruebas y en las demos. Sustituye a la decisión del 2026-11-30 (privada con enlace). Se cambia
en el panel de Vercel, no en el código. **Pendiente de que lo haga el usuario**; desde aquí no
se ha comprobado el despliegue ni qué pantalla aparece.

## Quitar la verificación

- **Si pide iniciar sesión o solicitar acceso en Vercel:** proyecto → *Settings → Deployment
  Protection → Vercel Authentication* → desactivar → *Save*. Deja sin esa protección **todos
  los despliegues existentes**, también los antiguos
  ([documentación](https://vercel.com/docs/deployment-protection/methods-to-protect-deployments/vercel-authentication)).
- **Si muestra una comprobación de seguridad del navegador, sin pedir cuenta:** puede ser
  Attack Mode. Proyecto → *Firewall → ⋯ → Disable Attack Mode*, si está activado
  ([documentación](https://vercel.com/docs/vercel-firewall/attack-mode)). Si no lo está,
  revisar las reglas del Firewall.
- **Comprobarlo** en una ventana privada: deben funcionar la portada, el buscador y el
  comparador. La documentación no dice si hay que volver a desplegar.

Sin la verificación, quien tenga la URL puede usar la web y la API, sin clave ni límite de
peticiones. `noindex` no impide el acceso. Siguen pendientes los puntos 2, 3 y 4 siguientes.

## Antes de subirla: decisiones

1. **Privada o pública. Decidido el 2026-12-01: sin verificación** (antes se recomendaba
   privada). En modo demo, la web y la API funcionan sin clave. Si es
   pública, cualquiera puede usarlas y no hay límite de peticiones: podría gastar la cuota de
   Vercel y hacer muchas consultas al ICGC y al Catastro en nuestro nombre. Con la protección
   de Vercel en **All Deployments**, la web y la API quedan privadas **sin poner claves en la herramienta**.
2. **Plan de Vercel.** Según sus [condiciones](https://vercel.com/legal/terms) (apartado 4, del
   19-10-2026), Hobby es solo para uso **personal o no comercial**, y Vercel puede desactivar
   proyectos. Enseñarla a inmobiliarias o inversores puede contar como uso comercial: usar un
   plan de pago o preguntar antes a Vercel.
3. **Comparador.** Usa coeficientes de la tesis de J. M. Raya, sin permiso comercial confirmado.
   No enseñarlo a inmobiliarias ni a inversores hasta aclararlo. Ahora está en el menú y en la
   portada. No se ha ocultado, porque el usuario pidió no bloquear nada. Su rango sale de datos
   de idealista18 (ODbL, citada en la web): revisar la licencia antes de un uso comercial o público.
4. **Antes de hacerla pública:** revisión legal (privacidad, licencias y condiciones del
   Catastro) y límite de peticiones.

## Pasos (los hace el usuario con su cuenta)

1. Commit y push de los cambios. Hasta entonces, Vercel solo vería la versión anterior, que
   envía las direcciones en la URL.
2. En Vercel: *Add New → Project* e importar `value_map` desde GitHub.
3. **Root Directory: `web`**. Framework: Vite (ya está en `vercel.json`). No hacen falta
   variables de entorno para la demo. No subir `.env` ni la contraseña de Supabase.
4. Desplegar y quitar la verificación (apartado anterior).
5. Abrir la web en una ventana privada: debe cargarse sin iniciar sesión en Vercel. Ya no hace
   falta un *Shareable Link*.

Con el repo conectado, **cada push a `main` publica una versión nueva**
([documentación](https://vercel.com/docs/git)). Si el repo es privado y el plan es Hobby, el
autor del commit tiene que ser el dueño de la cuenta de Vercel.

## Qué probar una vez desplegada

- [ ] Portada → buscar "Passeig de Gràcia 50" → se abre el mapa con su ficha.
- [ ] El mapa se ve y cambia de barrios a hexágonos al acercarse.
- [ ] Descarga de la ficha (confirma que la función encuentra `datos/`) y del informe en PDF.
- [ ] Comparador: dirección → edificio → vivienda (el Catastro podría bloquear a Vercel).
- [ ] En los registros de Vercel no aparecen direcciones ni referencias. **Mirar también las
      llamadas que hace la API al ICGC y al Catastro:** esas sí las llevan en la URL.
- [ ] Un móvil real.

### Lima (Perú)
- [ ] Elegir Perú arriba: la portada muestra el minimapa y el mapa abre Lima, con rótulos en español.
- [ ] Buscar «Avenida Larco 345, Miraflores»: sale la ficha y se descarga el PDF.
- [ ] Comparar dos departamentos con dirección: salen el precio por m² y las distancias.
- [ ] Abrir los enlaces del catastro (no se han comprobado).
- [ ] Volver a España: Barcelona y Sabadell siguen igual.

Las direcciones de Lima se envían a Photon (komoot), y el mapa base viene de OpenFreeMap.

## Diseño

- Portada nueva (`Inicio.jsx`, `inicio.css`) con un mapa SVG de notas reales (`siluetas.js`).
  Navegación y estilos comunes. Cada herramienta se descarga al abrirla.
- Esquema inspirado en Walk Score y AreaVibes (buscador, nota sencilla y pasos) y en la sección
  para empresas de PriceHubble. No se han copiado ni textos ni diseños. Se leyó el texto de sus
  portadas, no se vieron en pantalla. Sin testimonios, logos ni cifras inventadas.
- `noindex` en la página y en `vercel.json`: pide a los buscadores que no la muestren. **No
  impide el acceso.**
- **Claude Design:** la versión independiente (claude.ai/design) cierra como tarde el
  14-12-2026 y ahora está dentro de Claude. La herramienta de conexión de esta sesión solo
  sincroniza bibliotecas de componentes: no diseña pantallas ni cambia esta web. Se diseña
  directamente en el código. Si hace falta, se pueden explorar ideas en un diseño de Claude y
  pasarlas después a React.
