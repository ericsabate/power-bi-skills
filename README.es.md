# Skills de Power BI para agentes de IA

Tres skills gratis para Claude Code y GitHub Copilot. Lo pides con tus palabras y el agente cambia los archivos de tu informe.

[English version](README.md) · [Míralos en la web](https://ericsabate.github.io/es/skills.html)

![El mismo informe de Power BI antes y después de añadir un menú](img/before-after-es.jpg)

| Skill | Tú dices | Qué hace |
| --- | --- | --- |
| [power-bi-navigation](power-bi-navigation) | "Añade un menú lateral a este informe, con un panel de filtros por región y mes." | Pone uno de cinco menús en todas las páginas: grupos, árbol, iconos, pestañas o dock. También lo quita y deja los archivos como estaban. |
| [ai-ready-model](ai-ready-model) | "¿Este modelo está listo para Copilot? Arregla lo que sea seguro y redacta las descripciones que faltan." | Puntúa el modelo semántico, oculta claves, evita sumas por error y lista lo que necesita descripción. |
| [pbip-translate](pbip-translate) | "Haz una versión en español de este informe. Enséñame los textos antes de aplicarlos." | Reúne todos los textos en una lista y crea un segundo proyecto en el otro idioma. Tablas y medidas conservan su nombre. |

## Instalación

**Claude Code:** copia la carpeta del skill en `~/.claude/skills/`, o en `.claude/skills/` dentro de tu proyecto.

**GitHub Copilot en VS Code:** cópiala en `.github/skills/` de tu proyecto, o en `~/.copilot/skills/`.

Necesitas Python 3.9 o posterior y un informe guardado como proyecto de Power BI (Archivo > Guardar como > PBIP). Ciérralo en Power BI Desktop y guarda una copia antes de empezar.

## Qué se ha probado

- Power BI Desktop 2.151 en Windows, con los archivos validados con los esquemas públicos de Microsoft.
- Poner y quitar cada uno de los cinco menús devolvió exactamente los mismos archivos.
- Los botones se comprobaron en los archivos y en Desktop, no en el servicio de Power BI.

## Ideas y problemas

[Abre un issue](../../issues) o escríbeme por [LinkedIn](https://www.linkedin.com/in/ericsabate/).

Hecho por Eric Sabaté Muga. Licencia MIT. Power BI es una marca de Microsoft. Este es un proyecto independiente.
