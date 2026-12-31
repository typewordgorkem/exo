# exo, for a mixed Mac + Linux + NVIDIA cluster

[exo](https://github.com/exo-explore/exo) splits an AI model over the computers you own, so
together they run a model that none of them can hold alone. This fork makes that work when
one of the computers is a Linux PC with an NVIDIA card and the others are Macs.

It was built and tested on:

| Device | Chip | Memory | Link | Job |
|---|---|---|---|---|
| Mac mini | M1 | 8 GB | Gigabit Ethernet | Hosts exo: always on, serves the panel and the API |
| Linux PC | RTX 5070 Ti | 16 GB VRAM | 2.5 GbE port, Gigabit switch | Keeps the models on one SSD, runs half of the layers or more |
| MacBook Pro | M3 | 16 GB | Wi-Fi | Joins when it is there |

The branch is `mac-linux-cluster`, on top of upstream `a60b9569`. Everything not described
here works as in [upstream's README](https://github.com/exo-explore/exo#readme): the macOS
app, the API, custom models.

```mermaid
flowchart LR
  you["You: browser or API client"] -->|"macmini.local:52415"| mini
  subgraph LAN["Home network"]
    mini["Mac mini M1<br/>host, panel, API"]
    pc["Linux PC, RTX 5070 Ti<br/>half of the layers or more"]
    book["MacBook Pro M3<br/>the rest of it"]
    ssd[("256 GB SSD<br/>all models")]
  end
  mini <-->|Ethernet| pc
  book <-->|Wi-Fi or Ethernet| pc
  mini <-->|"Thunderbolt, if cabled"| book
  ssd --- pc
  ssd -.->|"NFS, read-only"| mini
  ssd -.->|"NFS, read-only"| book
```

## What was wrong, and what this fork does about it

| Problem in upstream | Why it happened | What changed here |
|---|---|---|
| Macs and Linux PCs refuse to join each other | exo only joins devices with the same build id. Macs built MLX from Git (`0.32.4.dev…`), Linux installed the package (`0.32.4`) | Both install the MLX 0.32.4 package, and the build date no longer counts. By Trevor Gordon, [#2626](https://github.com/exo-explore/exo/pull/2626) |
| An NVIDIA PC is given the wrong share of a model | exo reported the PC's system RAM instead of the card's memory | Free video memory is read from the driver (NVML) |
| Results drift on NVIDIA cards, 34 model tests fail | MLX multiplies matrices in the low-precision TF32 mode there | The model process starts with `MLX_ENABLE_TF32=0`. 26 of the 34 pass; the other 8 are Muse Spark, which needs a Metal kernel |
| Qwen4 35B is missing | Upstream's code is older than the model | Added from zongseung's [#2658](https://github.com/exo-explore/exo/pull/2658), and allowed on NVIDIA |
| The panel won't start Qwen4 although it fits | It compared free memory with the download (32 GB), but 11.5 GB of that stays on disk | It compares with the memory the model takes (20.6 GB) |
| Long prompts run the card out of memory | Prompts were read 4096 tokens at a time, and MLX kept almost all freed memory for itself | 1024 tokens at a time, at most 256 MB kept, and 2.5 GB of the card left free when a model is placed |
| The device graph in the panel flickers | It was erased and redrawn every second | Only what changed is updated |
| An NVIDIA PC looks like an unknown box | There was no icon for it | It is drawn as a graphics card with its name |
| Every device downloads the whole model again | Each one keeps its own copy | One device keeps the models, the others read them over the network (`EXO_MODELS_FROM_SHARE`) and wait while it downloads |
| A Mac restarted later never rejoins a PC that kept running | Only one side of each pair connects, on hearing the other's multicast. Many home switches stop passing multicast on after a few minutes, so that side may hear nothing | The other side connects when that doesn't happen within about five seconds |
| Qwen4 stops loading on a Mac that reads it over Wi-Fi | macOS ends GPU work that waits seconds for a file. Qwen4 also reads an 11.5 GB table from disk at every token | A Mac reading a shared folder prepares weights on the CPU, and the device that has the disk gets the first layers, where the table is used |
| On a Mac, exo started over SSH stops finding the others once the session closes | macOS refuses local network access to such a process | `cluster/install-mac.sh` runs it as a login item of the Mac, which macOS asks you to allow once |

## Connecting the devices

**PCs** join over Ethernet (or Wi-Fi, slower). There is nothing to configure:
devices on the same network find each other. Linux is tested. Windows is not: it would have to run the
Linux version under WSL2 with mirrored networking.

**Macs** should also be cabled to each other with Thunderbolt. What you get depends on the Mac:

| Macs | Cable | Link exo can use |
|---|---|---|
| Thunderbolt 5: M4 Pro, M4 Max, M3 Ultra or newer of that class | Thunderbolt 5 | **RDMA**, the fastest: one Mac reads the other's memory directly |
| Thunderbolt 3 or 4: M1, M2, M3 (except M3 Ultra) and the base M4 | Thunderbolt 3 or 4 | Thunderbolt Bridge: a normal network over the cable, up to 40 Gb/s. **No RDMA**: [Apple requires Thunderbolt 5](https://developer.apple.com/documentation/technotes/tn3205-low-latency-communication-with-rdma-over-thunderbolt) |
| Any | A USB-C charging cable | USB 2 networking, 480 Mb/s. It looks connected, but slower than Ethernet |

With three or more Macs and RDMA, every Mac needs a cable to every other one. The PC stays on
Ethernet, and a model that is split over it uses the normal network, not RDMA:

```mermaid
flowchart LR
  A["Mac 1"] <-->|TB5| B["Mac 2"]
  B <-->|TB5| C["Mac 3"]
  C <-->|TB5| A
  A ---|Ethernet| S["Switch"]
  S ---|Ethernet| P["Linux PC"]
```

Check the cable first. It must say `Up to 40 Gb/s` (or more) under a **connected device**, not
`No device connected`:

```bash
system_profiler SPThunderboltDataType
```

On Thunderbolt 5 Macs with macOS 26.2 or later, turn RDMA on once: shut down, hold the power
button until the startup options appear, open Options → Utilities → Terminal, then

```bash
rdma_ctl enable
```

Restart, and check that `rdma_ctl status` says `enabled` and `ibv_devices` lists a device. All
Macs need exactly the same macOS version. For models started from the panel, choose RDMA there.

## Installing

Every device needs git, [uv](https://github.com/astral-sh/uv), [Rust](https://rustup.rs) and
Node.js 18 or later. Linux also needs a current NVIDIA driver.

**1. On every device**, clone the branch and build the panel. On Macs keep it out of
`Documents`, `Desktop` and `Downloads`: macOS doesn't let a login item read those.

```bash
git clone -b mac-linux-cluster https://github.com/typewordgorkem/exo.git ~/exo
cd ~/exo/dashboard && npm install && npm run build && cd ..
```

**2. Install the packages** for that device:

```bash
uv sync --extra mlx-cuda13   # Linux with an NVIDIA card
uv sync --extra mlx          # Mac
```

`uv run --no-sync python -c "import mlx.core as mx; print(mx.default_device())"` must print
`Device(gpu, 0)`. Always use `--no-sync`: a plain `uv run` can remove what `--extra` installed.

**3. Share one model folder** from the Linux PC, to the Macs only and read-only. In
`/etc/exports.d/exo-models.exports`, with your folder and the Macs' addresses:

```
/mnt/models/exo-models 192.168.1.146(ro,insecure,all_squash,no_subtree_check) 192.168.1.106(ro,insecure,all_squash,no_subtree_check)
```

```bash
sudo systemctl enable --now nfs-server && sudo exportfs -ra
```

The Macs never see the disk's own format, only the network share, so ext4 is fine.

**4. On the Mac that hosts exo**, install it as a login item:

```bash
cluster/install-mac.sh 192.168.1.83:/mnt/models/exo-models --force-master
```

On the other Macs leave out `--force-master`. With `EXO_START_AT_LOGIN=false` before it, a Mac
joins only when `cluster.sh start` tells it to, which suits a laptop. If macOS asks for local
network or network volume access, allow it.

exo runs directly on the Mac, not in Docker: containers on macOS can't use the GPU, and exo's
device discovery doesn't cross Docker's own network.

**5. Start the cluster** from the Linux PC. It needs SSH access to the Macs:

```bash
MACS="macmini macbook" EXO_MODELS_DIR=/mnt/models/exo-models cluster/cluster.sh start
cluster/cluster.sh status
```

The panel is at `http://<host Mac>.local:52415`. It has no password: keep the port inside your
network.

## Benchmarks

Three everyday requests, with the models on the PC's SSD and the MacBook on Wi-Fi: a short
question, writing a Python function, and summarising a long text (4,000 to 5,200 tokens). The
speeds are token/s, the median of three runs after a warm-up. All models are 4-bit.

| Model | Runs on | Question | Code | Long text | Wait for the long text's first token |
|---|---|---|---|---|---|
| Llama 3.2 1B, 0.7 GB | PC only | 568 | 592 | 365 | 0.28 s |
| Llama 3.2 1B | MacBook only | 89 | 87 | 64 | 4.1 s |
| Llama 3.2 1B | Mac mini only | 78 | 73 | 54 | 4.8 s |
| Llama 3.2 1B | PC 8 + MacBook 7 + mini 1 layers | 83 | 84 | 75 | 3.9 s |
| Llama 3.2 1B | MacBook 12 + mini 4 layers | 51 | 51 | 44 | 4.9 s |
| Qwen3 30B A3B, 17.6 GB | PC 25 + MacBook 23 layers | 35 | 33 | 27 | 12.4 s |
| Qwen4 35B A3B, 20.6 GB | PC 20 + MacBook 20 layers | 25 | 24 | 21 | 14.7 s |

What that means:

- A model that fits on the graphics card should stay there. Split over three devices the small
  one is about seven times slower.
- Qwen3 30B and Qwen4 35B fit on none of the three devices. Split over two, they answer at 25
  to 35 token/s, faster than most people read.
- Reading long texts is where a split hurts most.
- Loading over Wi-Fi is slow: Qwen3 30B took 217 s, Qwen4 35B 242 s.

Run them yourself with `cluster/bench.py <model> <device>,<device>`.

## Limits

- Splitting a model that fits on one device makes it slower, never faster.
- A device that sleeps leaves the cluster, and a model split over it stops.
- With models on a network share, the PC with the disk has to be on, and loading is as slow as
  the network: 9 GB took the MacBook 3.5 minutes over Wi-Fi. To avoid that on one device, leave
  `EXO_MODELS_SHARE` out of its LaunchAgent, and it downloads its own copy.
- Upstream doesn't officially support mixing Macs and Linux.

## License

Apache 2.0, as upstream. exo is made by [exo labs](https://github.com/exo-explore/exo).
