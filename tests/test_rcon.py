"""RCON：长回话要收全，不回话要说得清楚，server.properties 照 Java 的写法读"""
import pytest

from core import rcon
from core.rcon import NoAnswer, Rcon, properties
from tests.fake import Server


@pytest.fixture
def server(tmp_path, monkeypatch):
    for k in ("HOST", "PORT", "PASSWORD"):
        monkeypatch.delenv(f"PEONY_RCON_{k}", raising=False)
    with Server(tmp_path) as s:
        yield s


def test_long_answers_arrive_whole(server):
    """服务器把长回话拆成 4096 字一包。正好装满一包的，也不会一直等下文"""
    for n in (10, 4095, 4096, 4097, 9000):
        server.trouble["say"] = "園" * n
        with Rcon.from_env(server.home) as rc:
            assert rc.cmd("say") == "園" * n and rc.cmd("list").startswith("There are 0")


def test_silence_is_reported_and_not_repeated(server):
    """不回话的那一句办没办成不知道：cmd 只说一遍，ask（只是问一问的）才再问"""
    server.trouble = {"function": "drop", "data get": ["drop"], "reload": "hang"}
    with Rcon.from_env(server.home) as rc:
        with pytest.raises(NoAnswer, match="连接断了"):
            rc.cmd("function peony:build")
        with pytest.raises(NoAnswer, match="等了 0.2 秒"):
            rc.cmd("reload", .2)
        assert "contents" in rc.ask("data get storage peony:state")
    assert len(server.said("function")) == 1 and len(server.said("data get")) == 2


def test_a_late_answer_is_not_taken_for_the_next(server):
    """等回话的当口按了 Ctrl+C，那句回话还在路上：下一句收到的，得是它自己的"""
    server.trouble["say"] = "上一句的回话"
    with Rcon.from_env(server.home) as rc:
        read = rc._read

        def stop(_):
            rc._read = read
            raise KeyboardInterrupt
        rc._read = stop
        with pytest.raises(KeyboardInterrupt):
            rc.cmd("say")
        assert rc.cmd("list").startswith("There are 0")


def test_refusals_are_shown_in_the_servers_own_words(server):
    with Rcon.from_env(server.home) as rc:
        with pytest.raises(SystemExit, match="Unknown or incomplete command"):
            rc.must("abracadabra", "ok")
        with pytest.raises(ValueError, match="太长"):
            rc.cmd("say " + "園" * 600)


def test_every_way_of_not_getting_in_says_what_to_do(server, tmp_path):
    with pytest.raises(SystemExit, match="没有 server.properties"):
        Rcon.from_env(tmp_path / "没有")
    server.write(**{"rcon.password": "另一个"})
    server.lines["rcon.password"] = "真的"
    with pytest.raises(SystemExit, match="密码不对"):
        Rcon.from_env(server.home).__enter__()
    server.write(**{"rcon.password": ""})
    with pytest.raises(SystemExit, match="没有写 rcon.password"):
        Rcon.from_env(server.home)
    server.write(**{"enable-rcon": "false"})
    with pytest.raises(SystemExit, match="没有开 RCON[^$]*enable-rcon=true"):
        Rcon.from_env(server.home)
    with pytest.raises(SystemExit, match="服务器开着吗"):
        Rcon(port=1, password="x").__enter__()


def test_environment_wins_over_the_file(server, monkeypatch):
    server.write(**{"rcon.password": "文件里的"})
    server.lines["rcon.password"] = "环境里的"
    monkeypatch.setenv("PEONY_RCON_PASSWORD", "环境里的")
    with Rcon.from_env(server.home) as rc:
        assert rc.cmd("list")


def test_properties_are_read_the_way_java_does(tmp_path):
    f = tmp_path / "server.properties"
    f.write_bytes("#注释\n!也是注释\r\nlevel-name=\\u7261\\u4e39\\u4ead\nmotd=a\\=b\\:c \\\\ d\n  rcon.password : p=q#1 \nempty=\nlong=one \\\n    two\nonly\nserver-ip 127.0.0.1\n".encode())
    p = properties(f)
    assert p == {"level-name": "牡丹亭", "motd": "a=b:c \\ d", "rcon.password": "p=q#1 ", "empty": "", "long": "one two", "only": "", "server-ip": "127.0.0.1"}
    f.write_bytes("level-name=caf\xe9\n".encode("latin-1"))                         # 老版本服务器写的不是 UTF-8
    assert properties(f)["level-name"] == "café" and rcon.LONGEST < 1460
