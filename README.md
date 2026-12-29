# AGV seguidor de linha

Carro que segue uma linha preta, com um STM32F411 programado em *bare-metal*. Enquanto anda, grava a telemetria, que é enviada por Bluetooth para o PC e usada para desenhar o percurso.

Projeto da cadeira de Laboratório de Sistemas da Licenciatura em Engenharia Eletrotécnica e de Computadores do ISEP, 2026/2027, feito por Gustavo Jesus Cunha e José Mário Padrão Esteves De Sousa.

## Pastas

| Pasta | Conteúdo |
|---|---|
| `firmware` | Código do microcontrolador, em C. Os periféricos estão em `Core/Src/drivers` e o controlo do carro em `Core/Src/app` |
| `scripts` | `agv.py`, o menu para controlar o carro a partir do PC |
| `hardware` | PCB desenhada em KiCad, com o esquemático em PDF e as vistas 3D |
| `recordings` | Telemetria usada nos gráficos e tabelas do relatório |
| `docs` | Datasheets, manuais e dados dos ensaios |

## Controlar o carro

O `agv.py` corre em Linux e precisa de duas bibliotecas.

```
pip install bleak matplotlib
python3 scripts/agv.py
```

| Tecla | O que faz |
|---|---|
| `1` | Arranca |
| `2` | Para |
| `+` e `-` | Muda a velocidade de 0,05 em 0,05 m/s, entre 0,30 e 0,90 |
| `t` | Para o carro, guarda a telemetria num CSV e desenha o percurso |
| `q` | Sai |

O carro guarda os últimos 10 s de andamento.

## Gravações

| Ficheiros | Ensaio |
|---|---|
| `v05_*`, `v07_*` e `volta*` | Voltas à pista a 0,50, 0,70 e 0,90 m/s |
| `v07_inv_*` | Voltas a 0,70 m/s no sentido contrário |
| `v07_kp030_*` | Voltas com o ganho do PD fixo a 0,30 |
| `degrau_*` | Resposta das rodas a um degrau, só com PI, só com feedforward e com os dois |
| `bat_07_2` | Tensão da bateria durante uma volta |
