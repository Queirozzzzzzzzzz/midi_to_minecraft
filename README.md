# world_builder

Gera um mapa de Minecraft Java (26.3) em que mobs em minecarts tocam as notas de um arquivo MIDI.

## Requisitos

- Python 3.10+
- `pip install -r requirements.txt` (necessário apenas para `build-sounds`)

## Comandos

Execute a partir de `apps/world_builder`:

| Comando | Função |
| --- | --- |
| `python -m world_builder analyze <midi>` | Resume trilhas, faixa de notas e polifonia |
| `python -m world_builder plan <midi>` | Mostra como as notas viram carrinhos |
| `python -m world_builder setup-pack` | Cria o datapack base no mundo |
| `python -m world_builder build-map` | Gera as funções que constroem o mapa |
| `python -m world_builder build-sounds` | Gera o resource pack com os sons dos animais |
| `python -m world_builder build-datapack <midi>` | Gera os carrinhos e os sons da música |

Opções úteis: `--world`, `--origin X Y Z`, `--spacing`, `--runway`, `--extension`, `--camera-fov`,
`--tracks`, `--seconds` (apenas `build-datapack`), `--length-ms` e `--f0 ANIMAL=HZ` (apenas `build-sounds`).

## Fluxo

1. `setup-pack`, `build-map`, `build-sounds` e `build-datapack <midi>`
2. No jogo, ative o resource pack `midinotes_sounds` em Opções > Pacotes de recursos
3. `/reload`
4. `/function notes:build`, `/function notes:camera` e `/function notes:start`

Para limpar: `/function notes:stop` e `/function notes:clear`.
