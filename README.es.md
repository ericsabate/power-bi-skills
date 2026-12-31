# Skills de Power BI para agentes de IA

Cinco skills gratis para Codex, Claude Code, GitHub Copilot y otros agentes de IA. Lo pides con tus palabras y el agente revisa o cambia los archivos de tu informe.

[English version](README.md) · [Míralas en la web](https://ericsabate.com/es/skills-power-bi.html)

![El mismo informe de Power BI antes y después de añadir un menú](img/before-after-es.jpg)

| Skill | Tú dices | Qué hace |
| --- | --- | --- |
| [report-check](report-check) | "Revisa este informe antes de que lo envíe. Empieza por lo que está roto." | Lista lo que deja de funcionar en 2027, lo que está roto y lo que cuesta leer, con una nota sobre 100. Lee proyectos, .pbix y .pbit, uno o una carpeta entera. Si se lo pides, también pone el tabulador en orden de lectura. |
| [power-bi-navigation](power-bi-navigation) | "Añade un menú lateral a este informe, con un panel de filtros por región y mes." | Pone uno de cinco menús en todas las páginas: grupos, árbol, iconos, pestañas o dock. También lo quita y deja los archivos como estaban. |
| [ai-ready-model](ai-ready-model) | "¿Este modelo está listo para Copilot? Arregla lo que sea seguro y redacta las descripciones que faltan." | Puntúa el modelo semántico, oculta claves, evita sumas por error y lista lo que necesita descripción. |
| [power-bi-date-table](power-bi-date-table) | "Añade una tabla calendario con festivos de España y compara las ventas con el año anterior." | Añade una tabla calendario (festivos de diez países, días laborables, año fiscal) unida a tus datos, y el acumulado, el año anterior, el crecimiento o los últimos 12 meses de tus medidas. |
| [pbip-translate](pbip-translate) | "Haz una versión en español de este informe. Enséñame los textos antes de aplicarlos." | Reúne todos los textos en una lista y crea un segundo proyecto en el otro idioma. Tablas y medidas conservan su nombre. |

## Pruébalo en un minuto

[examples/shops](examples/shops) es un informe pequeño con ocho fallos puestos a propósito. ¿Los ves todos?

![Una página con un gráfico roto, dos gráficos montados, un título pálido y un gráfico que se sale](img/example-faults.jpg)

Descarga este repositorio y pasa la revisión. Solo necesita Python:

```
python report-check/scripts/report_check.py examples/shops
```

Encuentra los ocho, tres de ellos dentro del modelo, donde la imagen no los enseña. También avisa de que faltan el diseño para móvil y la fecha de los datos. Las respuestas están en [examples](examples/README.md).

## Revisa cada cambio

Si tienes tus informes en GitHub como proyectos de Power BI, la misma revisión puede pasar en cada pull request. Se para cuando algo está roto o va a dejar de funcionar, y deja la lista en el resumen de la ejecución:

```yaml
name: Report check
on: pull_request
jobs:
  reports:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: ericsabate/power-bi-skills@main
        with: { path: ., fail-on: bug, lang: es }
```

Escribe `fail-on: 80` para pedir una nota, o `never` para tener solo la lista.

## Instalación

**Cualquier agente**, en una terminal con Node:

```
npx skills add ericsabate/power-bi-skills
```

Te pregunta qué skills quieres y para qué agente. Es una herramienta de [skills.sh](https://skills.sh), que cuenta las instalaciones de forma anónima.

**Codex**, en una terminal:

```
codex plugin marketplace add ericsabate/power-bi-skills
codex plugin add power-bi-skills@ericsabate
```

O copia la carpeta de la skill en `~/.agents/skills/`, o en `.agents/skills/` dentro de tu proyecto. Después pide lo que necesitas, o escribe `$` y el nombre de la skill.

**Claude Code**, dentro de una sesión:

```
/plugin marketplace add ericsabate/power-bi-skills
/plugin install power-bi-skills@ericsabate
```

O copia la carpeta de la skill en `~/.claude/skills/`, o en `.claude/skills/` dentro de tu proyecto.

**GitHub Copilot en VS Code:** copia la carpeta en `.github/skills/` de tu proyecto, o en `~/.copilot/skills/`.

**Otros agentes:** las skills siguen el formato abierto [Agent Skills](https://agentskills.io), un texto y un programa. Copia la carpeta donde tu agente busca las skills. Varios leen `.agents/skills/`.

Necesitas Python 3.9 o posterior, Node 18 o posterior para la tabla calendario, y un informe guardado como proyecto de Power BI (Archivo > Guardar como > PBIP). Ciérralo en Power BI Desktop y guarda una copia antes de empezar.

## Qué se ha probado

- El trabajo lo hacen los programas, que son los mismos para todos los agentes.
- Codex 0.164 encuentra las cinco skills, instaladas como plugin o copiadas en `.agents/skills/`.
- report-check, power-bi-navigation, ai-ready-model y pbip-translate se probaron en Power BI Desktop 2.161 en Windows, con los archivos validados con los esquemas públicos de Microsoft.
- Poner y quitar cada uno de los cinco menús devolvió exactamente los mismos archivos. Los cinco también sustituyen el menú que trae cada plantilla de ericsabate.com.
- Cada una de las 73 reglas de report-check tiene su prueba, con un fallo puesto a propósito, y la [versión para el navegador](https://ericsabate.com/es/revisar-informe-power-bi.html) tiene que decir lo mismo.
- report-check da 69 sobre 100 a un primer borrador recargado y 100 a su versión rehecha. La nota es una vara de medir de la skill, no una métrica de Microsoft, y no sabe si tus cifras son correctas.
- Los botones se comprobaron en los archivos y en Desktop, no en el servicio de Power BI.
- power-bi-date-table se comparó con Power BI Desktop 2.161: 14 tablas calendario de 2.922 días y 80.580 valores de medidas de tiempo, todos iguales a los del programa.

## Lo mismo sin agente

Estas páginas gratis funcionan en el navegador: [revisor de informes](https://ericsabate.com/es/revisar-informe-power-bi.html), [medidas y columnas sin usar](https://ericsabate.com/es/medidas-columnas-sin-usar-power-bi.html), [tabla calendario](https://ericsabate.com/es/tabla-calendario-power-bi.html), [medidas de tiempo](https://ericsabate.com/es/medidas-inteligencia-tiempo-power-bi.html), [medidas SVG](https://ericsabate.com/es/medidas-svg-power-bi.html) y [temas](https://ericsabate.com/es/generador-temas-power-bi.html).

## ¿Quieres el informe entero montado?

Report Studio es la de pago. Monta las páginas sobre tu propio modelo: menú, filtros, tarjetas, gráficos, tooltips y una guía. [Mira un informe antes y después](https://ericsabate.com/es/skills-power-bi.html).

## Ideas y problemas

Si una skill te ha ahorrado tiempo, una estrella ayuda a que la encuentre más gente. Y si ha fallado en algo, me sirve todavía más saberlo: [abre un issue](../../issues) o escríbeme por [LinkedIn](https://www.linkedin.com/in/ericsabate/).

Hecho por Eric Sabaté Muga. Licencia MIT. Power BI es una marca de Microsoft. Este es un proyecto independiente.
