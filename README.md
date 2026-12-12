# meteor-scatter

Detecção de meteoros por rádio, em Cedro-CE, com RTL-SDR.

Quando um meteoro entra na atmosfera (80-110 km de altura) ele deixa uma trilha ionizada que reflete
ondas de rádio por 0,1 a alguns segundos. Um transmissor distante, que normalmente não chega aqui,
aparece por um instante no receptor: um "eco" ou "ping".

## Plano
1. **Passivo (agora):** achar uma estação FM distante (500-1500 km) num canal que fica vazio aqui
   e contar os ecos. Não precisa transmitir nada.
2. **Ativo (depois):** beacon CW próprio (licença de beacon) com um receptor RTL-SDR distante
   ou outra configuração, usando o mesmo software de detecção e registro.

## Antena para a faixa FM
![Dipolo FM](docs/antena-fm.png)

Dipolo horizontal de meia onda em 98 MHz: 2 × 72 cm de fio de 1,5 mm², RG-6 direto com choke de 6 voltas.
Use o RTL-SDR **sem** o SpyVerter. Desenho: `python3 docs/antena_fm.py docs/antena-fm.svg`.

### Fixação no mastro
![Dipolo FM no mastro](docs/antena-fm-mastro.png)

Tubo de ¾" (25 mm) atravessando um tê de 25 mm, bucha de redução 60 × 25 mm e mastro de PVC de 2" (60 mm),
preso em dois pontos. Desenho: `python3 docs/antena_fm_mastro.py docs/antena-fm-mastro.svg`.

## Dois RTL-SDR no mesmo Pi
O Pi do radio-shams pode rodar os dois. Cada dongle precisa de um número de série próprio, gravado
com só ele plugado (depois desplugue e plugue de novo):

| dongle | serial | uso |
|---|---|---|
| radio-shams (com SpyVerter) | `00000020` | `device = "00000020"` no `config.toml` do radio-shams |
| FM / meteoros | `00000100` | padrão do `fmhunt` (`--device` muda) |

```bash
rtl_eeprom -d 0 -s 00000100
```

## Caçar a estação FM
Uma noite inteira de varredura de 76 a 108 MHz (faixa FM estendida + normal), canais de 200 kHz:

```bash
python3 -m meteorscatter.fmhunt scan --hours 10 hunt.csv
```

De manhã:

```bash
python3 -m meteorscatter.fmhunt analyze hunt.csv --png hunt.png
```

O relatório classifica cada canal:

| tipo | significado |
|---|---|
| **candidato** | vazio aqui (menos de 3 dB acima do piso), mas com ecos curtos (até 8 s), pelo menos 2 e mais que o dobro da taxa de ecos falsos |
| fraco | sinal contínuo de 3-10 dB: estação distante sempre presente |
| local | estação forte da região |
| vazio | nada |

Cada salto do `rtl_power` (~2 MHz) tem um ganho diferente; a análise mede cada canal contra o ruído
do próprio salto. O ruído sozinho também produz "ecos" de vez em quando: o relatório mostra essa taxa
de ecos falsos, medida nos canais vazios, e só chama de candidato o canal que passa do dobro dela.

Ecos de meteoros de verdade aumentam de madrugada, com pico perto das 6 h; o relatório mostra os ecos
por hora dos melhores candidatos. Ecos longos (mais de 8 s) aparecem em separado: costumam ser aviões
ou propagação troposférica.

A potência de cada canal é o percentil 75 dos bins nos ±75 kHz em volta do centro: uma rádio FM ocupa
a maior parte do canal e levanta esse valor, enquanto interferências estreitas (spurs do Pi, da USB ou do
outro dongle), mesmo várias, ocupam poucos bins e não levantam.
Para tirar a dúvida num canal, veja o espectro dele:

```bash
python3 -m meteorscatter.fmhunt detail hunt.csv 92.7
```

Estação = um morro largo de ~150-200 kHz; spur = uma linha só. Ganho alto demais (com rádios locais
fortes) cria estações "fantasmas" por intermodulação: compare uma varredura curta com `--gain 30`.

Limitação: o `rtl_power` percorre a faixa em saltos de ~2 MHz, então cada canal só é observado uma fração
do tempo. Serve para comparar canais; depois de escolher o canal, o registro definitivo será contínuo
num canal só.

## Testes
`python3 -m pytest -q` (não precisa de rádio).
