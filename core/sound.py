"""园子里的声音：檐下的风铃、庵里的钟、溪水、树上的鸟。只有走近的人听得见，轻轻的；/function peony:sound_off 关掉。

声音都用游戏自带的，不加资源包。哪里响，写在总平面的 sounds() 里；这里只管每一种是什么声音、多响、隔多久一回。
游戏里没有莺也没有风铃：莺用鹦鹉平日的叫声提高音调，风铃用紫水晶的轻响。
"""

from core.world import spot

BEAT = 50                                                       # 一轮几刻：两秒半。水声那段录音两秒七，一轮接着一轮，不断
KINDS = {                                                       # 声音的名字，音量，音高（随手挑一个），一轮里响的机会。游戏自己还要乘一道：紫水晶 .2，鹦鹉 .7，钟 12，所以铃写得大、钟写得小
    "風鈴": ("block.amethyst_block.chime", 2, (.7, .8, .95), .067),
    "金鈴": ("block.amethyst_block.chime", 1.2, (1.6, 1.85), .067),
    "鐘": ("block.bell.use", .03, (.5,), .017),
    "水": ("block.water.ambient", .3, (.95,), 1),
    "鶯": ("entity.parrot.ambient", .25, (1.75, 1.9, 2), .045),
}


def functions(plan):
    """{函数名: 命令}。sound 每隔一轮自己叫自己一回；园子没造好、说过不要声音，就停在那里"""
    state, tell = "storage peony:state", 'tellraw @s {{"text":"{}","color":"gray"}}'.format
    out = []
    for kind, at, r in plan.sounds():
        name, loud, tones, often = KINDS[kind]
        luck = often / len(tones)
        maybe = "" if luck >= 1 else f'if predicate {{condition:"minecraft:random_chance",chance:{luck:.3g}}} '
        out += [f"execute {maybe}positioned {spot(at)} run playsound minecraft:{name} ambient @a[distance=..{r}] ~ ~ ~ {loud:g} {t:g}" for t in tones]
    return {
        "sound": [f"execute unless data {state} {{done:1b}} run return 0", f"execute if data {state} hush run return 0", f"schedule function peony:sound {BEAT}t",
                  "execute unless entity @a[predicate=peony:here] run return 0", *out],
        "sound_on": [f"data remove {state} hush", "function peony:sound", tell("園子裏的聲音開着")],
        "sound_off": [f"data modify {state} hush set value 1b", "schedule clear peony:sound", tell("園子裏的聲音關掉了。要再開，輸入 /function peony:sound_on")]}
