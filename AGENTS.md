# 协作说明

照《牡丹亭》原文，在 Minecraft 1.21.4 里重建杜丽娘的后花园。先读 [工程架构](docs/工程架构.md)（怎么拼、有哪些坑），动某一处之前读 [原文考证](docs/原文考证.md) 里它的那一行，动构件之前读 [营造法则](docs/营造法则.md)。

## 改完必跑

```bash
uv run ruff check .
uv run pytest
uv run rebuild.py check
```

`check` 有一项不过就不算完成。动了外观还要出图自己看过：

```bash
uv run rebuild.py render <键名> --only <键名,旁边的键名> --view "x,y,z,yaw,pitch" --out output/a.jpg
```

机位的 y 是眼睛的高度：站在平地上是 -58.4。

## 约定

- 总平面只写在 `config/site_plan.py`。各处的代码不写死别处的坐标。
- 一处一个文件，放在 `sites/`；几处都要用的做法放进 `kit/`。
- 部件互相覆盖、堵住通道都会记下来，次数必须是零。真要相接，在总平面的 `joins` 里写明。
- 引剧本的句子标上齣名，例如「牡丹亭畔，芍藥闌邊」（驚夢），用繁体原字；`checks/quotes.py` 会逐字核对。
- 原文没有的东西要写明是借名还是补建。
- 改了总平面就重画园图：`uv run rebuild.py map`。

## 不要做

- 没有得到明确同意，不要对真实存档所在的服务器跑 `rebuild.py build`。试建用另外一个目录。
- 不要把服务器密码写进仓库。
