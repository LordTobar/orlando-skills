# /court — Estructura de carpetas

Cuando ejecutas `/court <idea>`, se crea esta estructura en `.court/` del directorio actual:

```
.court/
├── ULTIMO                          ← apunta al juicio más reciente
├── expediente.md                   ← el caso escrito por Claude antes de init
└── 20261211-143022/                ← carpeta del juicio (timestamp)
    ├── expediente.md               ← copia del caso
    ├── state.json                  ← estado interno (jurado, semilla)
    ├── conteo.json                 ← conteo de votos
    ├── VEREDICTO.md                ← veredicto final renderizado
    ├── instrucciones/              ← briefs que lee cada sub-agente
    │   ├── apertura-fiscalia.md
    │   ├── apertura-defensa.md
    │   ├── replica-fiscalia.md
    │   ├── replica-defensa.md
    │   ├── jurado-jurado-01.md ... jurado-jurado-12.md
    │   └── juez-juez.md
    ├── apertura/                   ← declaraciones de apertura
    │   ├── fiscalia.md
    │   └── defensa.md
    ├── replica/                    ← réplicas
    │   ├── fiscalia.md
    │   └── defensa.md
    ├── jurado/                     ← votos individuales
    │   ├── jurado-01.md ... jurado-12.md
    └── juez/                       ← sentencia del juez
        └── juez.md
```

Cada juicio vive en su propia carpeta con timestamp.
Si lanzas otro `/court`, se crea una carpeta nueva sin pisar la anterior.
