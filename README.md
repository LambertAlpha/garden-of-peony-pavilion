# Garden of Peony Pavilion | 遊園驚夢

English | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md)

> So every purple and every red is out in bloom, and all of it is left to a broken well and a fallen wall.
>
> 原來姹紫嫣紅開遍，似這般都付與斷井頹垣。
>
> — Tang Xianzu (湯顯祖), *The Peony Pavilion* (《牡丹亭》), 1598

This project rebuilds the back garden of Du Liniang (杜麗娘), the heroine of *The Peony Pavilion*, in Minecraft, following the text of the play.

![The whole garden from above, seen from the south](docs/images/garden.jpg)

Not one block was placed by hand. The garden is first built in memory, measured, walked through the way a visitor would, and rendered as pictures to look at. Then it is written into the game in one go, read back, and compared block by block.

![Garden map](docs/site-plan.svg)

## What is in the garden

There are 22 places, arranged in the order of the play along one route that you can walk without jumping.

| Area | Places | Source in the play |
|---|---|---|
| Entrance (入園) | Gate Hall\* (門廳), Small Courtyard (小庭深院), Schoolroom (閨塾), Garden Gate (園門) | "standing in a small, deep courtyard" (「人立小庭深院」, scene 10, 驚夢); "the garden gate stands wide open, and the flower keepers are all gone" (「園門洞開，守花的都不在」, scene 12, 尋夢) |
| West garden (西園) | Broken Well and Fallen Wall (斷井頹垣), Bramble Rose Arbor (荼蘼花架), Green Hall (翠軒), Painted Boat (畫船), Pond Lodge (池館) | "clouds at dawn, rolled-up blinds at dusk, a green hall against a glowing sky; fine rain, light wind, a painted boat on hazy water" (「朝飛暮捲，雲霞翠軒；雨絲風片，煙波畫船」, scene 10) |
| North shore (北岸) | Peony Pavilion (牡丹亭), Peony Railing (芍藥闌), Swing (鞦韆), Taihu Rocks (太湖石) | "by the Peony Pavilion, beside the peony railing" (「牡丹亭畔，芍藥闌邊」, scene 10); "past the carved railing, around the swing" (「捱過雕闌，轉過鞦韆」, scene 12) |
| Behind the rocks (石後) | Great Plum Tree (大梅樹), Neglected Grave (荒墳), Half-Fallen Pavilion (半亭), Plum Blossom Shrine (梅花庵觀) | "where no one is about, suddenly a great plum tree" (「無人之處，忽然大梅樹一株」, scene 12); "nothing but a half-fallen pavilion in rubble, and thorn bushes all over the ground" (「只見半亭瓦礫，滿地荊榛」, scene 35, 回生); "take part of the back garden and build a 'Plum Blossom Shrine' there" (「割取後園，起座『梅花菴觀』」, scene 20, 鬧殤) |
| East and south shores (東岸南岸) | Ribbon-Washing Water Pavilion (濯纓水閣), Winding Walkway Pavilion\* (曲廊亭), Stone Boat\* (石舫), Distant Fragrance Hall\* (遠香堂), Rain-Listening Hall\* (聽雨軒) | "through wisps of mist, the water pavilion in ruins, the painted boat cast aside" (「斷煙中見水閣摧殘，畫船拋躱」, scene 24, 拾畫) |

The five places marked \* are not in the play. The Gate Hall was added; the other four borrow their names and looks, mostly from gardens in Suzhou. The play says only what stands next to what, and what comes into view first. It gives no sizes and no compass directions, so this garden was worked out from the text; it is not a restoration of an original. The choices made for each place are explained in [Textual research](docs/textual-research.md).

## Install

1. **Minecraft Java Edition 1.21.4.** It has to be exactly this version. In the launcher, create a new installation, choose version 1.21.4, and start it once so that it downloads. In other versions, blocks and commands are written differently and do not match.
2. **[uv](https://docs.astral.sh/uv/getting-started/installation/).** It installs Python and the few libraries this project needs.
3. **This repository.** On the GitHub page, click Code → Download ZIP and unzip it; if you know git, just clone it.

Open a terminal and go to the repository folder. Run all the commands below from there. The first run downloads what it needs by itself, so you have to be online.

This has been run successfully on a Mac with Apple silicon. The code allows for Windows, Linux and Intel Macs wherever they need it, but it has not been tried on such machines.

## Take a look first

You can look without starting the game. This draws the Peony Pavilion; the picture is `output/mu_dan.jpg`:

```bash
uv run rebuild.py render mu_dan
```

For another place, use another key; they are all listed in the [Site plan](docs/site-plan.md). The textures are read from the 1.21.4 installed on your computer and are not in this repository. If the game is not installed in the default location, first point the environment variable `MC_CLIENT_JAR` at the game's `versions/1.21.4/1.21.4.jar`.

## Walk around in it

1. Export the garden as a data pack:

   ```bash
   uv run rebuild.py datapack output/peony-garden
   ```

   This takes about half an hour. There are more than 600,000 small pieces, such as window lattices, flowers and leaves, and for each one it first has to work out where it can be seen from. If the screen stands still, it is calculating, not broken. When it is done, there are two new folders in `output/`: `peony-garden` is what the garden uses from day to day, and `peony-parts` is used only while building.

2. Start the game, click **Singleplayer** → **Create New World**, and set the three tabs one after another:
   - **Game**: set Game Mode to Creative, with Allow Cheats on.
   - **World**: set World Type to Superflat, and turn Generate Structures off. If you leave it on, a village may appear on this land, and the build does nothing when it finds anything else there.
   - **More**: click Data Packs, drag the two folders `peony-garden` and `peony-parts` in together, move both from the left side to the right, and click Done.

   The game warns you that this world uses experimental settings. Just continue: the data pack has a biome of its own, which gives the water and the grass their spring colors. You will see the warning again every time you open this world.

3. Once you are in the world, press T to open chat, click the line of gold text, and press Enter; or type this yourself:

   ```
   /function peony:build
   ```

The garden is built in less than a minute, and you end up in front of the main gate. By then `peony-parts` has switched itself off and no longer takes up memory. Do not delete it; you need it to build again. In Video Settings, set Render Distance to 16. It decides how far away the small pieces can be seen; if you set it lower, the distant ones disappear early.

If you only want to look around, type `/gamemode adventure` first, so that you do not remove a block by accident. When you want to fly, switch back with `/gamemode creative`.

To go through the garden in the order of the play, press T to open chat and click ［往下一處］ ("next place"). It takes you from one place to the next. Where the play has a line about a place, you get that line too. If you would rather walk, the line at the bottom says which way the next place is and how many steps away.

| Type this | What it does |
|---|---|
| `/trigger peony.go`<br>`/trigger peony.go set 2` | Next place; previous place. The same as clicking the text in chat |
| `/function peony:morning`<br>`/function peony:dusk`<br>`/function peony:rain` | Morning; dusk; rain |
| `/function peony:sound_off`<br>`/function peony:sound_on` | The garden has wind chimes, a bell, running water and birdsong, which you hear only when you come close. Turn them off; turn them on |
| `/trigger peony.fine set 2`<br>`/trigger peony.fine set 3`<br>`/trigger peony.fine set 1` | For when the picture is not smooth. It changes only what you see yourself: fewer small pieces (［少放些］ in chat); fewer still (［再少些］); back to everything (［全放］) |

This much detail is hard on the computer. These are the frames per second measured on a fanless M3 MacBook Air (picture 2560×1440, render distance 16, with Sodium installed). Each number is the average of six spots in the garden, with the most crowded spot in parentheses:

| | Shaders off | Shaders on (Complementary Reimagined) |
|---|---|---|
| Everything | 59 (41) | 14 (10) |
| Fewer | 84 (66) | 21 (15) |
| Fewer still | 109 (106) | 24 (18) |
| No small pieces at all | 103 (102) | 29 (23) |

By default you see as much as the computer can keep up with. When you walk in, the most important pieces appear first and the rest fill in over about twenty seconds; if the game falls behind, it goes back to fewer by itself and tries again later. This garden aims first to look right, then to run fast. Once the computer heats up, the numbers drop by another 20 to 30 percent. If it does not run smoothly, try these in order:

1. Turn off shaders first; that makes the biggest difference.
2. If it is still not smooth, type `/trigger peony.fine set 2`. In the distance there are fewer flowers and less railing carving, and some roof ridges and tiles go missing. With `set 3`, only what is near you and the larger pieces are left.
3. If you must have shaders, turn off Entity Shadows under Performance Settings in the shader settings. This gains a frame or two per second, and from then on the small pieces have no shadows.

The launcher's default 2 GB of memory is enough for the game; raising it to 4 GB does not make it faster.

## Build it on a server

If you already have a 1.21.4 server, you can build the garden straight into it. The server has to be vanilla (Paper and Fabric have not been tried), its world has to be superflat, and it needs 2 GB of memory (`java -Xmx2G …`). Run the commands on the computer that the server runs on.

1. Open `server.properties` in the server folder with a text editor, change these four lines, and restart the server:

   ```properties
   enable-rcon=true
   rcon.password=<make one up; do not reuse one from elsewhere>
   server-ip=127.0.0.1
   view-distance=16
   ```

   The `server-ip` line lets only this computer connect. To let other people in to play, leave it out; but do not open the RCON port (25575) on your router, because anyone who gets the password can do anything on the server.
   The `view-distance` line is for seeing far: how far away the small pieces can be seen is worked out for a render distance of 16, and if the server's is shorter, the distant ones disappear early. Set Render Distance to 16 in the game too.

2. With the server running, run this (replace `~/minecraft-server` with your server folder):

   ```bash
   uv run rebuild.py build --server ~/minecraft-server
   ```

3. The first time, the colors of the water and the grass do not change until the server has restarted once. Type `stop` in the server window and start the server again; a few seconds later they change by themselves.

The command first runs all the checks, then looks at the land, backs up the save, builds the garden, and finally reads the save back and compares it block by block. The whole run takes about half an hour, most of it spent working out where the small pieces can be seen from; the land itself is worked on for only ten seconds or so. If anything is wrong at any step, it stops and says why:

- **If there is anything else on that land, it does nothing.** The garden takes up x −44 to 163 and z −44 to 133, and everything already in there is cleared away. If there are buildings, chests with things in them, or animals someone keeps, it lists them one by one and then stops. If you are sure you want none of it, add `--force`.
- **If the backup cannot be made, it does nothing.** The whole save is copied to `<repository name>-backups/`, next to the repository folder. To put it somewhere else, add `--backup <folder>`.
- **The rules of the whole world change too:** peaceful difficulty, time stopped in the morning, no rain, no mobs spawning, no plants growing, and the spawn point moved to the main gate. The difficulty lasts only until the next time the server restarts; to keep it peaceful for good, write `difficulty=peaceful` in `server.properties`. If you do not want these changes, add `--keep-rules`; then the plants grow wild and there are monsters at night.
- **The world border serves as a clock.** While someone is in the garden, the border closes in by up to 100,000 blocks (it starts out about 60 million blocks wide). That is the only way the data pack can tell how much real time has passed, and so whether the game is keeping up. When everyone has left, the border goes back. If you have set a border of your own, it is left alone.
- **People outside the garden are not disturbed.** Anyone standing on the building site is moved to the main gate.

If `A single server tick took 60.00 seconds` appears in the log, the computer could not keep up and the server stopped itself. Write `max-tick-time=-1` in `server.properties`, restart, and run the command again; it builds from the beginning.

If you play full screen on the same Mac that runs the server, macOS turns on Game Mode: the game gets the processor first and everything else is held back, the server included. The small pieces then appear late, and you may be pulled back while you move. Move the pointer to the top of the screen, click the game controller in the menu bar and turn Game Mode off, or play in a window.

When many people come, each of them sees fewer small pieces, so that the server can keep up. With six people walking around separately, the server needs about 45 milliseconds for one tick; as long as it is no more than 50, there is no lag.

## Go back

1. Type `stop` in the server window and wait for it to exit.
2. Put back this server's most recent backup (backups of a half-built garden do not count):

   ```bash
   uv run rebuild.py restore --server ~/minecraft-server
   ```

   If you added `--backup <folder>` when you built the garden, add the same thing here; otherwise it looks in the usual place for backups.

3. Start the server again.

The current save is not deleted; it is renamed and left alongside. The backups you have are listed one by one: which day each is from, whether it was made before or after the garden was built, and whether it belongs to another server. To put back a different one, add `--from <backup folder name>`. A backup from another server is also put back only if you name it this way.

Singleplayer worlds have no automatic backup. To keep a way back, before you build, select the world in the world list, click **Edit**, and make a backup.

## Change it

```bash
uv run rebuild.py check                                  # build it once and run all the checks, about five minutes
uv run rebuild.py render mu_dan --only mu_dan,shao_yao   # build only two places and draw them, a minute or two per round
uv run rebuild.py map                                    # redraw the garden map
uv run pytest
```

Where to change what:

| To change | See |
|---|---|
| Hills, water, walls, paths, and what stands where | [config/site_plan.py](config/site_plan.py) |
| The buildings and furnishings of one place | [sites/](sites/), one file for each place |
| How roofs, columns and beams, railings, Taihu rocks, flowers and trees are made | [kit/](kit/), shared by the whole garden |
| Terrain, banks, covered walkways, bridges and paths, and the plants that do not belong to one place | [landscape/](landscape/) |
| The relations given in the play, whether you can walk through, whether everything is properly supported | [checks/](checks/) |
| The data pack, getting it into a server, sounds | [core/](core/) |
| Where the tour stands and which way it looks | The `STOP` line in the file of each place, measured from the center of that place |
| Drawing pictures | [render/](render/), ray tracing with the blocks and the vanilla textures |

For how it is put together and what the pitfalls are, see [Architecture](docs/architecture.md). For how roofs, walls, rocks and water are made, and their sizes, see [Building rules](docs/building-rules.md). For the coordinates of each place, see the [Site plan](docs/site-plan.md). These documents are written in Chinese.

## Background

This is coursework for a class on classical Chinese drama. The first version was made in April 2026 and had 19 buildings; how it was built is recorded in the [Build log](docs/build-log.md). The old design drafts and code are kept in [docs/archive](docs/archive/). For the present version, the whole play was read again, the plan was redrawn, the building parts were remade, and the garden was rebuilt place by place.

## License

The code is under the [MIT](LICENSE) license. The original text of *The Peony Pavilion* is in the public domain. Not an official Minecraft product; not approved by or associated with Mojang or Microsoft.
