# Playbook de {{name}}

Cómo se hace cada tarea. El auditor propone cambios con `kingdom.py proponer`; el dueño decide, y cada cambio se mide antes y después.

1. **Lee** el encargo entero, tu ficha (con sus lecciones) y solo los documentos que pide.
2. **Mira** el estado real antes de tocar nada (`git status`, pruebas, el fichero que vas a cambiar).
3. **Haz** el cambio mínimo que cumple el encargo, dentro de tus rutas.
4. **Prueba**: ejecuta la prueba que lo demuestra. Si no existe, escríbela.
5. **Documenta**: si tocaste código, toca el documento de su tema en el mismo commit.
6. **Commitea** solo tus rutas: `git add ruta1 ruta2` y `git commit -m "..." -- ruta1 ruta2`.
7. **Informa** en 10 líneas como máximo: qué hiciste, cómo se comprobó y qué queda pendiente.

## Lo que funcionó
Trucos que pasaron la revisión (los añade el reino solo cuando un guardia dice `VEREDICTO: OK: <truco>`; máximo 10).
