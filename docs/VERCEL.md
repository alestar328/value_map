# Enseñar Value Map en Vercel (2026-11-30)

**Todavía no está publicado.** La web está preparada, pero falta el commit y el push, y que el
usuario decida quién puede verla.

**Decidido por el usuario (2026-11-30): privada con enlace**, sin claves propias.

## Antes de subirla: decisiones

1. **Privada (recomendado) o pública.** En modo demo, la web y la API funcionan sin clave. Si es
   pública, cualquiera puede usarlas y no hay límite de peticiones: podría gastar la cuota de
   Vercel y hacer muchas consultas al ICGC y al Catastro en nuestro nombre. Con la protección
   de Vercel en **All Deployments**, la web y la API quedan privadas **sin poner claves en la herramienta**.
2. **Plan de Vercel.** Según sus [condiciones](https://vercel.com/legal/terms) (apartado 4, del
   19-10-2026), Hobby es solo para uso **personal o no comercial**, y Vercel puede desactivar
   proyectos. Enseñarla a inmobiliarias o inversores puede contar como uso comercial: usar un
   plan de pago o preguntar antes a Vercel.
3. **Comparador.** Usa coeficientes de la tesis de J. M. Raya, sin permiso comercial confirmado.
   No enseñarlo a inmobiliarias ni a inversores hasta aclararlo. Ahora está en el menú y en la
   portada. No se ha ocultado, porque el usuario pidió no bloquear nada.
4. **Antes de hacerla pública:** revisión legal (privacidad, licencias y condiciones del
   Catastro) y límite de peticiones.

## Pasos (los hace el usuario con su cuenta)

1. Commit y push de los cambios. Hasta entonces, Vercel solo vería la versión anterior, que
   envía las direcciones en la URL.
2. En Vercel: *Add New → Project* e importar `value_map` desde GitHub.
3. **Root Directory: `web`**. Framework: Vite (ya está en `vercel.json`). No hacen falta
   variables de entorno para la demo. No subir `.env` ni la contraseña de Supabase.
4. Desplegar. **Nada más terminar y antes de compartir el enlace:** *Settings → Deployment
   Protection → Vercel Authentication → All Deployments*. "Standard Protection" **no protege
   los dominios de producción**. Hasta cambiarlo, la web puede quedar pública unos minutos.
5. Abrir la web en una ventana privada: debe pedir iniciar sesión en Vercel.
6. Crear un **Shareable Link** y abrirlo en una ventana privada. Hobby solo permite
   [uno por cuenta](https://vercel.com/docs/deployment-protection/methods-to-bypass-deployment-protection/sharable-links).
   La documentación da a entender que funciona sin cuenta y en producción, pero no lo dice
   expresamente: **probarlo antes de una reunión**.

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
