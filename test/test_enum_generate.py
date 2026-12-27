"""zotorq_enum_generate 的测试（G1–G8）。

黄金输出位于 test/expected/。向后兼容用例（G2）的期望文件由扩展前的生成器（提交 58df691）
基于 test/data/compat/ 中的通用测试用 YAML 生成，
不得以新版生成器重新生成；含属性的样例（G1）的期望文件可在审阅生成结果后，
以环境变量 ZOTORQ_ENUM_UPDATE_GOLDEN=1 运行本测试重新写入。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
GENERATOR = HERE.parent / "scripts" / "enum_generate.py"
DATA = HERE / "data"
EXPECTED = HERE / "expected"
UPDATE_GOLDEN = os.environ.get("ZOTORQ_ENUM_UPDATE_GOLDEN") == "1"


def run_generator(args, cwd):
    return subprocess.run(
        [sys.executable, str(GENERATOR), *[str(a) for a in args]],
        cwd=cwd,
        capture_output=True,
        text=True,
    )


def generate_dir(config_dir: Path, cwd: Path, parent: str, extra=()):
    """以 CMake 宏 zotorq_enum_generate_api() 相同的参数运行目录模式；输出路径取相对路径，使清单可比较。"""
    return run_generator(
        [
            "--config-dir", config_dir,
            "--cpp-out-root", "out/include",
            "--py-out-root", "out/python",
            "--cmake-manifest", "out/enums_manifest.cmake",
            "--parent-namespace", parent,
            "--quiet",
            *extra,
        ],
        cwd,
    )


def generate_single(yaml_path: Path, cwd: Path, extra=()):
    cwd.mkdir(parents=True, exist_ok=True)
    return run_generator(
        [
            "--input", yaml_path,
            "--cpp-out", "out/local.hpp",
            "--py-package-dir", "out/py",
            "--quiet",
            *extra,
        ],
        cwd,
    )


def tree(root: Path):
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts
    }


def assert_same_tree(actual: Path, expected: Path):
    got, want = tree(actual), tree(expected)
    assert sorted(got) == sorted(want)
    for name in want:
        assert got[name] == want[name], f"{name} 与期望文件不同"


def copy_config(src: Path, dst: Path) -> Path:
    shutil.copytree(src, dst)
    return dst


# --------------------------------------------------------------------------- G1 黄金输出


def test_g1_golden_directory_mode(tmp_path):
    config = copy_config(DATA / "attributes", tmp_path / "config")
    result = generate_dir(config, tmp_path, "demo")
    assert result.returncode == 0, result.stderr
    if UPDATE_GOLDEN:
        shutil.rmtree(EXPECTED / "attributes", ignore_errors=True)
        shutil.copytree(tmp_path / "out", EXPECTED / "attributes")
    assert_same_tree(tmp_path / "out", EXPECTED / "attributes")


def test_g1_golden_single_file_mode(tmp_path):
    result = generate_single(DATA / "attributes_single" / "local.yaml", tmp_path)
    assert result.returncode == 0, result.stderr
    if UPDATE_GOLDEN:
        shutil.rmtree(EXPECTED / "attributes_single", ignore_errors=True)
        shutil.copytree(tmp_path / "out", EXPECTED / "attributes_single")
    assert_same_tree(tmp_path / "out", EXPECTED / "attributes_single")


# --------------------------------------------------------------------------- G2 向后兼容


def test_g2_backward_compatible_output(tmp_path):
    config = copy_config(DATA / "compat" / "demo", tmp_path / "config")
    result = generate_dir(config, tmp_path, "demo")
    assert result.returncode == 0, result.stderr
    assert_same_tree(tmp_path / "out", EXPECTED / "compat" / "demo")


# --------------------------------------------------------------------------- G3 校验 V1–V8

COMMON = """\
version: 1
namespace: common
level:
  type: uint8
  items:
    - {name: INFO, value: 1}
    - {name: SHUTDOWN, value: 4}
"""


def fault_file(attributes: str, items: str, extra: str = "", namespace: str = "alpha") -> str:
    return (
        f"version: 1\nnamespace: {namespace}\nfault:\n  type: int32\n"
        + textwrap.indent(attributes, "  ")
        + "  items:\n"
        + textwrap.indent(items, "    ")
        + extra
    )


GOOD_ATTRS = "attributes:\n  level: {ref: level}\n"
GOOD_ITEM = "- {name: STALE, value: 2101001, level: SHUTDOWN}\n"

# (编号, 规则, {文件名: 内容}, 出错的文件, 错误信息中应含的位置)
INVALID_CASES = [
    ("v1_not_mapping", "V1",
     {"common.yaml": COMMON, "alpha.yaml": fault_file("attributes: [level]\n", GOOD_ITEM)},
     "alpha.yaml", "fault.attributes"),
    ("v1_empty", "V1",
     {"common.yaml": COMMON, "alpha.yaml": fault_file("attributes: {}\n", GOOD_ITEM)},
     "alpha.yaml", "fault.attributes"),
    ("v1_bad_name", "V1",
     {"common.yaml": COMMON,
      "alpha.yaml": fault_file("attributes:\n  Level: {ref: level}\n",
                               "- {name: STALE, value: 2101001, Level: SHUTDOWN}\n")},
     "alpha.yaml", "fault.attributes.Level"),
    ("v2_reserved_name", "V2",
     {"common.yaml": COMMON,
      "alpha.yaml": fault_file("attributes:\n  desc: {ref: level}\n",
                               "- {name: STALE, value: 2101001, desc: SHUTDOWN}\n")},
     "alpha.yaml", "fault.attributes.desc"),
    ("v2_function_clashes_with_section", "V2",
     {"common.yaml": COMMON,
      "alpha.yaml": fault_file(
          GOOD_ATTRS, GOOD_ITEM,
          "fault_level:\n  type: uint8\n  items:\n    - {name: A, value: 1}\n")},
     "alpha.yaml", "fault.attributes.level"),
    ("v3_unknown_key", "V3",
     {"common.yaml": COMMON,
      "alpha.yaml": fault_file("attributes:\n  level: {ref: level, default: INFO}\n", GOOD_ITEM)},
     "alpha.yaml", "fault.attributes.level"),
    ("v3_ref_not_string", "V3",
     {"common.yaml": COMMON,
      "alpha.yaml": fault_file("attributes:\n  level: {ref: 1}\n", GOOD_ITEM)},
     "alpha.yaml", "fault.attributes.level"),
    ("v4_missing_section", "V4",
     {"common.yaml": COMMON,
      "alpha.yaml": fault_file("attributes:\n  level: {ref: severity}\n", GOOD_ITEM)},
     "alpha.yaml", "fault.attributes.level"),
    ("v4_defined_twice", "V4",
     {"common.yaml": COMMON,
      "other.yaml": COMMON.replace("namespace: common", "namespace: other")
      .replace("INFO, value: 1", "LOW, value: 2").replace("SHUTDOWN, value: 4", "HIGH, value: 3"),
      "alpha.yaml": fault_file(GOOD_ATTRS, GOOD_ITEM)},
     "alpha.yaml", "fault.attributes.level"),
    ("v4_self_reference", "V4",
     {"common.yaml": COMMON,
      "alpha.yaml": fault_file("attributes:\n  same: {ref: fault}\n",
                               "- {name: STALE, value: 2101001, same: STALE}\n")},
     "alpha.yaml", "fault.attributes.same"),
    ("v4_chained_reference", "V4",
     {"common.yaml": COMMON,
      "alpha.yaml": fault_file(GOOD_ATTRS, GOOD_ITEM),
      "beta.yaml": "version: 1\nnamespace: beta\nwrapper:\n  type: int32\n"
                   "  attributes:\n    kind: {ref: fault}\n"
                   "  items:\n    - {name: W, value: 1, kind: STALE}\n"},
     "beta.yaml", "wrapper.attributes.kind"),
    ("v5_missing_attribute", "V5",
     {"common.yaml": COMMON,
      "alpha.yaml": fault_file(GOOD_ATTRS, "- {name: STALE, value: 2101001}\n")},
     "alpha.yaml", "fault.items[0]"),
    ("v5_unknown_value", "V5",
     {"common.yaml": COMMON,
      "alpha.yaml": fault_file(GOOD_ATTRS, "- {name: STALE, value: 2101001, level: FATAL}\n")},
     "alpha.yaml", "fault.items[0].level"),
    ("v5_value_not_string", "V5",
     {"common.yaml": COMMON,
      "alpha.yaml": fault_file(GOOD_ATTRS, "- {name: STALE, value: 2101001, level: 4}\n")},
     "alpha.yaml", "fault.items[0].level"),
    ("v6_unknown_item_key", "V6",
     {"common.yaml": COMMON,
      "alpha.yaml": fault_file("", "- {name: STALE, value: 2101001, level: SHUTDOWN}\n")},
     "alpha.yaml", "fault.items[0]"),
    ("v7_different_declaration", "V7",
     {"common.yaml": COMMON,
      "alpha.yaml": fault_file(GOOD_ATTRS, GOOD_ITEM),
      "beta.yaml": fault_file("", "- {name: OTHER, value: 2201001}\n", namespace="beta")},
     "beta.yaml", "fault"),
    ("v7_duplicate_entry_differs", "V7",
     {"common.yaml": COMMON,
      "alpha.yaml": fault_file(GOOD_ATTRS, GOOD_ITEM),
      "beta.yaml": fault_file(GOOD_ATTRS, "- {name: STALE, value: 2101001, level: INFO}\n",
                              namespace="beta")},
     "beta.yaml", "fault"),
    ("v8_reserved_file_name", "V8",
     {"common.yaml": COMMON, "enums.yaml": fault_file(GOOD_ATTRS, GOOD_ITEM)},
     "enums.yaml", "enums"),
]


@pytest.mark.parametrize(
    "files,bad_file,location,rule",
    [pytest.param(c[2], c[3], c[4], c[1], id=c[0]) for c in INVALID_CASES],
)
def test_g3_validation_rules(tmp_path, files, bad_file, location, rule):
    config = tmp_path / "config"
    config.mkdir()
    for name, content in files.items():
        (config / name).write_text(content, encoding="utf-8")
    result = generate_dir(config, tmp_path, "demo")
    assert result.returncode != 0
    assert f"[{rule}]" in result.stderr, result.stderr
    assert bad_file in result.stderr, result.stderr
    assert location in result.stderr, result.stderr
    assert not (tmp_path / "out").exists(), "校验失败时不得写出任何文件"


def test_g3_valid_reference_passes(tmp_path):
    config = tmp_path / "config"
    config.mkdir()
    (config / "common.yaml").write_text(COMMON, encoding="utf-8")
    (config / "alpha.yaml").write_text(fault_file(GOOD_ATTRS, GOOD_ITEM), encoding="utf-8")
    result = generate_dir(config, tmp_path, "demo")
    assert result.returncode == 0, result.stderr


# --------------------------------------------------------------------------- G4 C++ 编译

CPP_CHECK = HERE / "cpp" / "attributes_static_test.cpp"


def test_g4_cpp_compiles_and_static_asserts_hold(tmp_path):
    config = copy_config(DATA / "attributes", tmp_path / "config")
    assert generate_dir(config, tmp_path, "demo").returncode == 0
    single = generate_single(DATA / "attributes_single" / "local.yaml", tmp_path / "single")
    assert single.returncode == 0, single.stderr
    compiler = os.environ.get("CXX") or shutil.which("g++") or shutil.which("c++")
    assert compiler, "未找到 C++ 编译器"
    result = subprocess.run(
        [
            compiler, "-std=c++17", "-Wall", "-Wextra", "-Wpedantic", "-Werror",
            "-I", str(tmp_path / "out" / "include"),
            "-I", str(tmp_path / "single" / "out"),
            "-o", str(tmp_path / "attributes_static_test"),
            str(CPP_CHECK),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    run = subprocess.run([str(tmp_path / "attributes_static_test")])
    assert run.returncode == 0


# --------------------------------------------------------------------------- G5 Python 导入

PY_CHECK = """
import demo.enums as agg
import demo.alpha as alpha
from demo.common import level, action
assert alpha.fault_level(2101001) is level.SHUTDOWN
assert alpha.fault_action(alpha.fault.SLOW) is action.RECORD
assert alpha.fault_level(9900001) is None
assert alpha.FAULT_LEVEL[int(alpha.fault.STALE)] is level.SHUTDOWN
assert agg.fault_level(2201001) is level.SHUTDOWN
assert agg.fault_action(2107003) is action.RECORD
assert agg.fault_level(0) is None
assert agg.FAULT_ACTION == {2101001: action.DAMP, 2107003: action.RECORD, 2201001: action.DAMP}
assert "fault_level" in alpha.__all__ and "FAULT_ACTION" in alpha.__all__
import py
assert py.event_severity(20) is py.severity.HIGH
assert py.event_severity(30) is None
"""


def test_g5_python_import_without_parent_init(tmp_path):
    config = copy_config(DATA / "attributes", tmp_path / "config")
    assert generate_dir(config, tmp_path, "demo").returncode == 0
    single = generate_single(DATA / "attributes_single" / "local.yaml", tmp_path / "single")
    assert single.returncode == 0, single.stderr
    assert not (tmp_path / "out" / "python" / "demo" / "__init__.py").exists()
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(tmp_path / "out" / "python"), str(tmp_path / "single" / "out")]
    )
    result = subprocess.run(
        [sys.executable, "-c", PY_CHECK], env=env, capture_output=True, text=True,
        cwd=tmp_path,
    )
    assert result.returncode == 0, result.stderr


# --------------------------------------------------------------------------- G6 --check


def test_g6_check_detects_changed_attribute(tmp_path):
    config = copy_config(DATA / "attributes", tmp_path / "config")
    assert generate_dir(config, tmp_path, "demo").returncode == 0
    assert generate_dir(config, tmp_path, "demo", ["--check"]).returncode == 0
    alpha = config / "alpha.yaml"
    alpha.write_text(
        alpha.read_text(encoding="utf-8").replace("level: INFO", "level: SHUTDOWN"),
        encoding="utf-8",
    )
    result = generate_dir(config, tmp_path, "demo", ["--check"])
    assert result.returncode != 0
    assert "out of date" in result.stderr


# --------------------------------------------------------------------------- G7 单文件模式


def test_g7_single_file_mode_rejects_reference_to_other_file(tmp_path):
    result = generate_single(DATA / "attributes" / "alpha.yaml", tmp_path)
    assert result.returncode != 0
    assert "[V4]" in result.stderr
    assert "alpha.yaml" in result.stderr and "fault.attributes.level" in result.stderr


def test_g7_directory_mode_without_parent_rejects_cross_file_reference(tmp_path):
    config = copy_config(DATA / "attributes", tmp_path / "config")
    result = run_generator(
        ["--config-dir", config, "--cpp-out-root", "out/include", "--py-out-root",
         "out/python", "--quiet"],
        tmp_path,
    )
    assert result.returncode != 0
    assert "[V4]" in result.stderr


# --------------------------------------------------------------------------- G8 输出稳定


def test_g8_regeneration_is_stable(tmp_path):
    config = copy_config(DATA / "attributes", tmp_path / "config")
    assert generate_dir(config, tmp_path, "demo").returncode == 0
    first = tree(tmp_path / "out")
    stamps = {p: p.stat().st_mtime_ns for p in (tmp_path / "out").rglob("*") if p.is_file()}
    for path in stamps:
        os.utime(path, ns=(1_000_000_000, 1_000_000_000))
    assert generate_dir(config, tmp_path, "demo").returncode == 0
    assert tree(tmp_path / "out") == first
    for path in stamps:
        assert path.stat().st_mtime_ns == 1_000_000_000, f"{path} 被重写"
