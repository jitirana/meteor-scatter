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

### Teste de ganho e de ruído do local (`fmhunt gain`)

Regra prática do guia do UK Meteor Beacon: suba o ganho até o ruído de fundo começar a subir por
causa da antena e pare aí; e compare o fundo com a antena e com uma **carga de 50 Ω** no lugar dela
(2 resistores de 100 Ω em paralelo num conector). Uns +5 dB com a antena = local silencioso; bem mais
de +10 dB = muito ruído de origem humana. O ganho fica **fixo** (sem AGC) no `fmwatch`, para não achatar os ecos.

Com o `fmwatch` parado (o dongle precisa estar livre), num canal **vazio** (sem estação):

```bash
python3 -m meteorscatter.fmhunt gain --mhz 95.3 --save carga.json                  # 1) carga de 50 Ω no lugar da antena
python3 -m meteorscatter.fmhunt gain --mhz 95.3 --save antena.json --load carga.json  # 2) antena ligada
```

Para cada ganho do R820T ele mede o fundo em ±50 kHz em volta do canal e quantas amostras saturam
o conversor (sinais fortes, como FM local). No fim diz a diferença antena − carga, se o local é
silencioso ou ruidoso e o **ganho recomendado**, que vai em `gain` na seção `[watch]` do `config.toml`.
Sem `--load`, sugere o ganho em que o fundo para de acompanhar o ganho.

## Registro contínuo de meteoros (`fmwatch`)
Depois que a caça escolher o canal, o `fmwatch` fica escutando **só esse canal**, 24 h por dia:

- o `rtl_sdr` entrega o sinal a 250 kS/s centrado no canal;
- a cada 0,1 s a potência do canal (percentil 75 dos ±75 kHz, imune aos spurs) é comparada com a linha
  de base dos últimos 60 s;
- passou do limiar (6 dB ou 5 desvios, o que for maior): começa um **eco**; até 8 s é **meteoro**,
  mais que isso é **longo** (avião, troposfera);
- cada eco vai para o log diário e tem o espectrograma salvo (`.npz`, ~20-60 kB).

Código próprio; as ideias e o formato RMOB seguem os detectores de meteoros por rádio usuais
(como o MeteorRadio, de rabssm), sem copiar código.

```bash
cp config.example.toml config.toml        # edite watch.mhz com o canal escolhido
python3 -m meteorscatter.fmwatch run      # Ctrl+C para parar
```

Para rodar sempre, também depois de reiniciar:

```bash
sudo cp systemd/fmwatch.service /etc/systemd/system/ && sudo systemctl daemon-reload
```

```bash
sudo systemctl enable --now fmwatch
```

Dados em `~/meteor-data`:

| arquivo | conteúdo |
|---|---|
| `logs/fmwatch_AAAAMMDD.csv` | todos os ecos (UTC): duração, pico em dB, desvio de frequência, tipo |
| `logs/RAAAAMMDD_Cedro-CE.csv` | só os meteoros, no formato **RMOB** (rede mundial de observadores) |
| `AAAAMMDD/AAAAMMDD_HHMMSS_d.npz` | espectrograma de cada eco (2 s antes até 1 s depois) |
| `AAAAMMDD/AAAAMMDD_HHMMSS_d_iq.npz` | IQ bruto de cada meteoro (0,5 s antes até 1 s depois, ~1–2 MB), para ouvir a estação; apagado após `iq_days` (14 dias) |
| `logs/cobertura_AAAAMMDD.csv` | segundos realmente observados em cada hora (UTC), para o mapa mensal separar "zero meteoros" de "Pi desligado" |

Ver um eco e o resumo por hora (hora local):

```bash
python3 -m meteorscatter.fmwatch plot ~/meteor-data/20261214/20261214_063005_2.npz
```

```bash
python3 -m meteorscatter.fmwatch report --day 2026-12-14 --png dia.png
```

Ouvir a estação que refletiu no meteoro (demodula o FM do IQ gravado e gera um WAV, 25 kHz mono).
Uma vinheta ou a voz do locutor dizem qual estação — e de qual cidade — o meteoro iluminou:

```bash
python3 -m meteorscatter.fmwatch audio ~/meteor-data/20261214/20261214_063005_2.npz
```

Mapa mensal (dias × horas, o "colorgramme" do RMOB); horas sem observação ficam em cinza hachurado:

```bash
python3 -m meteorscatter.fmwatch month 2026-12 --png dezembro.png
```

Instale o `chrony` para a hora do Pi ficar exata (os registros usam o relógio do sistema):

```bash
sudo apt install -y chrony
```

## CMS: painel público, relatório diário e saúde da estação

O **CMS (Ceará Meteor Scatter)** é a face pública da estação: um painel em inglês em
<https://cms.jitirana.it.eu.org/>, um relatório diário no celular pelo ntfy e o acompanhamento da saúde do Pi.

```
fmwatch ──► SQLite (cms.sqlite) ──► cms web (127.0.0.1:8090) ──► cloudflared ──► cms.jitirana.it.eu.org
                   │                                   
                   ├──► cms notify (08:30) ──► ntfy ──► celular
                   └──► cms crosscheck (GMN) / cms cleanup (mensal)
```

- O `fmwatch` grava no banco **só o que identificou**: cada eco (hora, duração, força, tipo meteoro/longo,
  provável chuva de meteoros), as horas em que o receptor esteve ligado e, a cada 5 min, a saúde do Pi
  (temperatura, subtensão, disco, relógio NTP, ruído do receptor).
- **Constelação/chuva provável:** uma estação de rádio sozinha não sabe de onde o meteoro veio. Cada eco
  recebe a chuva *mais provável*: uma das chuvas da IMO ativa naquela data, com o radiante acima do
  horizonte de Cedro, pesada contra o fundo esporádico. É estatística, não medição.
- **Confirmação cruzada:** `cms crosscheck` baixa o arquivo diário de trajetórias da Global Meteor Network
  e marca (✓ GMN) os ecos que coincidem com um meteoro filmado (±3 s, até 800 km do ponto de reflexão).
  Para o ponto de reflexão, informe em `[watch]` a posição aproximada do transmissor FM (`tx_lat`, `tx_lon`).
  O formato do arquivo da GMN não pôde ser conferido daqui; rode `cms crosscheck` no Pi e veja a
  mensagem no rodapé do painel. A comparação com o RMOB fica para depois.
- **Privacidade:** o painel mostra só "Cedro, Ceará, Brazil" e o locator HI03, nunca as coordenadas.
  O servidor só responde GET, só serve os arquivos de `meteorscatter/web` e escuta apenas em 127.0.0.1.
- **Limpeza automática (mensal):** os ecos e as horas observadas ficam para sempre (são poucos KB por dia);
  amostras de saúde com mais de 90 dias e arquivos de espectrograma/IQ/WAV com mais de 30 dias são apagados.

![Painel CMS com dados simulados](docs/cms-dashboard.png)

### Testar sem antena (TEST DATA)

```bash
python3 -m meteorscatter.cms demo --days 30     # 30 dias simulados, marcados como TEST DATA
python3 -m meteorscatter.cms web                # abra http://IP-do-pi:8090 (ou via túnel)
python3 -m meteorscatter.cms notify --dry-run   # mostra o relatório diário sem enviar
python3 -m meteorscatter.cms purge-test         # apaga tudo o que for TEST DATA
```

Enquanto houver dados simulados, o painel mostra uma faixa amarela "TEST DATA" e o relatório avisa.

### ntfy (relatório diário no celular)

1. Instale o app **ntfy** (Android/iOS) e assine um tópico com nome longo e difícil de adivinhar,
   por exemplo `cms-pu7now-` seguido de letras aleatórias (quem souber o nome pode ler).
2. No `config.toml`, seção `[ntfy]`, coloque esse nome em `topic`.
3. Teste: `python3 -m meteorscatter.cms notify` (envia na hora).

### Publicar com Cloudflare Tunnel (grátis)

O Pi serve o painel; o túnel do Cloudflare o publica sem abrir portas no roteador. Se o Pi cair, o site cai junto.

1. O domínio `jitirana.it.eu.org` precisa estar no Cloudflare (painel do Cloudflare → *Add a site*, e
   no eu.org apontar os *nameservers* para os que o Cloudflare indicar).
2. No Pi:
   ```bash
   # instale o cloudflared: repositório apt da Cloudflare (pkg.cloudflare.com) ou o .deb arm64
   # dos releases em github.com/cloudflare/cloudflared
   cloudflared tunnel login
   cloudflared tunnel create cms
   cloudflared tunnel route dns cms cms.jitirana.it.eu.org
   ```
3. Crie `~/.cloudflared/config.yml`:
   ```yaml
   tunnel: cms
   credentials-file: /home/pi/.cloudflared/<ID-DO-TUNEL>.json
   ingress:
     - hostname: cms.jitirana.it.eu.org
       service: http://localhost:8090
     - service: http_status:404
   ```
4. Instale como serviço (ele passa a ler `/etc/cloudflared/config.yml`):
   ```bash
   sudo mkdir -p /etc/cloudflared && sudo cp ~/.cloudflared/config.yml ~/.cloudflared/*.json /etc/cloudflared/
   sudo sed -i 's#/home/pi/.cloudflared#/etc/cloudflared#' /etc/cloudflared/config.yml
   sudo cloudflared service install
   ```

### Serviços (systemd)

```bash
sudo cp systemd/cms-*.service systemd/cms-*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now cms-web.service cms-daily.timer cms-cleanup.timer
```

- `cms-web`: o painel (porta 8090, só local).
- `cms-daily.timer`: todo dia às 08:30 (horário de Fortaleza) roda o cruzamento com a GMN e envia o relatório.
- `cms-cleanup.timer`: dia 1º de cada mês, 04:10, faz a limpeza.

## Fase 2: beacon CW PU7NOW/B em 6 m

Beacon próprio em **50,067 MHz** (planejado: 50,069 MHz), CW, indicativo **PU7NOW/B**, locator
**HI03LJ**. Licença PU7NOW (classe C, beacon): 6 m, CW, **até 100 W na saída do transmissor**.
Fica no segmento de beacons (50,060-50,080 MHz), fora das frequências de QSO em CW.

![Beacon 6 m](docs/beacon-6m.png)

Ligações pino a pino (Nano, Si5351, DS3231, atenuador, módulo, alimentação):

![Ligações do beacon](docs/beacon-wiring.png)

Montagem em placa universal ilhada (fenolite ou fibra, 10 × 15 cm), vista por cima e por baixo, com
lista de material (cores dos resistores, códigos dos capacitores):

![Placa do beacon](docs/beacon-pcb.png)

Chaveamento suave (+ PTT) numa plaquinha separada, para quem já montou o Nano e o Si5351 em outra placa: esquema,
montagem em ponte de terminais e em placa universal ilhada (≈ 6 × 3 cm). O 1000 µF fica na entrada, antes do Q2:

![Chaveamento suave do beacon](docs/beacon-chave.png)

Construção do filtro passa-baixa 6 m (caixa metálica à parte, ligada por RG-58 curto). Bobinas de ar de fio 1 mm e
capacitores classe 1 de 500 V ou mais (C1 e C7 = 2 × 120 pF em série). Fica depois do módulo de 2 W (na fase 2b, antes do
linear); com esses capacitores também aguenta ficar depois de um linear de até ~50 W que não tenha filtro próprio:

![Filtro passa-baixa 6 m](docs/beacon-filtro.png)

Montagem na caixa metálica com o Arduino Uno + Si5351 (módulo pronto com SMA), a ponte do chaveamento, o
atenuador SMA de 10 dB, o módulo de 2 W no fundo e o 7805 na parede, com as medidas da caixa:

![Caixa do beacon](docs/beacon-caixa.png)

Atenuador de 10 dB caseiro (π 100 / 68 / 100 Ω numa plaquinha cobreada, estilo Manhattan), no lugar do
atenuador SMA comprado, entre o Si5351 e o módulo de 2 W:

![Atenuador 10 dB caseiro](docs/beacon-atenuador.png)

Antena do beacon: a **delta loop de 6 m** (PU2OKE), triângulo com a ponta para baixo, alimentada na ponta
(50 Ω, polarização horizontal). Mastro de PVC 50 mm com T e buchas para o cano de ¾", choke de 6 voltas no
mastro, altura, ajuste da ROE e para onde virar (frente em ~200°):

![Delta loop 6 m](docs/antena-delta.png)

- **Firmware:** `beacon/PU7NOW_Beacon/PU7NOW_Beacon.ino` (Arduino IDE; usa só `Wire` e `SoftwareSerial`,
  driver próprio do Si5351). Configuração no topo do sketch: frequência, `XTAL_HZ` (calibração),
  velocidade, janela de horário (local) e pinos.
- **Ciclo** (alinhado ao UTC, a cada 2 min): 0,5 s sem portadora, `VVV DE PU7NOW/B HI03LJ` a 12 WPM
  (~25 s), 0,5 s sem portadora, depois **portadora contínua** até o próximo ciclo (~78 % do tempo).
  É a portadora que o receptor distante mede; o meteoro a reflete por 0,1 a alguns segundos.
- **Relógio (`TIME_SOURCE` no topo do sketch):**
  - `TIME_RTC`: módulo **DS3231** na mesma I2C do Si5351 (VCC 5 V, GND, SDA → A4, SCL → A5).
    Acerte uma vez pelo monitor serial (115200, "Nova linha"): `T 03:15:00` = hora **UTC** (local + 3).
    A bateria de botão guarda a hora; se o relógio parar ou sumir, o beacon não transmite.
  - `TIME_GPS`: GPS NEO-6M (TX do GPS → D4); se o GPS cair, segue o relógio por 1 h e depois para.
  - `TIME_NONE` (padrão por enquanto, até o DS3231 ser instalado): sem relógio; transmite sempre que
    estiver ligado (limite o horário com um timer de tomada na fonte). Com o DS3231, troque para `TIME_RTC`.
- **Horário:** 00-08 h local por padrão (o pico dos meteoros é de madrugada), com `TIME_RTC` ou `TIME_GPS`.
- **Arduino:** Nano ou Uno, mesmo sketch e mesmos pinos.
- **Alimentação:** carregador de notebook de 19,5 V (HP 65 W, 3,33 A) em J1: vai direto para o chaveamento
  suave do módulo de 2 W e, por um **7805** fora da placa (com dissipador, 104 na entrada e na saída), para o
  **pino 5V** do Nano (o VIN não é usado). O 7805 dissipa ~1 W: (19,5 − 5) V × ~70 mA.
- **Saídas do Nano:** D6 `KEY` (chaveamento suave da alimentação do módulo de 2 W: sem cliques) e
  D7 `PTT` (amplificador linear: liga 50 ms antes da RF e solta 50 ms depois).
- **Fase 2a:** Si5351 → atenuador 10 dB → módulo de 2 W → filtro passa-baixa 6 m → antena.
  **Fase 2b:** + amplificador linear de 6 m comprado (PTT pelo D7), rodando bem abaixo do máximo
  (portadora contínua aquece).
- **Teste em bancada:** `TIME_NONE` (transmite assim que liga) numa carga fantasma de 50 Ω; meça a
  frequência e calibre `XTAL_HZ_novo = XTAL_HZ × (medida / TX_HZ)`.
- **Cuidado com o próprio receptor FM:** a 2ª harmônica (100,13 MHz) cai na faixa FM; o filtro é
  obrigatório e o canal do `fmwatch` deve ficar longe de 100,1 MHz.
- **Receptor:** precisa ficar longe do beacon (500-1500 km). Teste do firmware: `sh beacon/tests/run.sh`
  (também roda dentro do `pytest`).

Desenhos: `python3 docs/beacon_6m.py docs/beacon-6m.svg`, `python3 docs/beacon_wiring.py docs/beacon-wiring.svg`,
`python3 docs/beacon_pcb.py docs/beacon-pcb.svg` (confere a placa contra a lista de ligações antes de desenhar) e
`python3 docs/beacon_filtro.py docs/beacon-filtro.svg` e
`python3 docs/beacon_caixa.py docs/beacon-caixa.svg` e
`python3 docs/beacon_chave.py docs/beacon-chave.svg` (confere a plaquinha contra o esquema) e
`python3 docs/beacon_atenuador.py docs/beacon-atenuador.svg` e
`python3 docs/antena_delta.py docs/antena-delta.svg`.

## Testes
`python3 -m pytest -q` (não precisa de rádio).
