# zotorq_enum_generate

从一个目录下的多份 YAML 定义生成 C++ 与 Python 枚举，保证两端取值和文案一致。

## YAML 格式

```yaml
version: 1
namespace: demo      # 子命名空间；父命名空间由 --parent-namespace 传入（CMake 中是包名）

# 顶层 key 即枚举名，可自由增删段；type 决定 C++ 底层类型与取值范围
api_id:
  type: int64
  items:
    - name: PING
      value: 1001
      desc: 发起心跳请求

code:
  type: int32
  items:
    - name: OK
      value: 0
      desc: 成功
```

生成前会校验：段名必须匹配 `^[a-z][a-z0-9_]*$`、每段必须提供 `type` 和 `items`
（`type` 支持 `int8`/`uint8`/`int16`/`uint16`/`int32`/`uint32`/`int64`/`uint64`）、
条目名称必须匹配 `^[A-Z][A-Z0-9_]*$`、同一段内 name/value 不重复、
取值不超出 `type` 对应的整数范围。新增枚举段只需改 YAML，无需修改生成器。

跨文件时额外约束：

- 同名段在不同文件中必须使用相同的 `type`；
- **同名段的 value 必须全局唯一**，否则扁平辅助函数无法确定唯一名称；
- name、value、desc 三者完全相同的条目（例如各文件都写的 `UNKNOWN = 0`）允许重复，会静默去重。

条目只允许 `name`、`value`、`desc` 与所在段声明的属性名，出现其他键即报错（0.2.0 起；此前被静默忽略）。
目录模式下 YAML 的文件名不得为 `enums`，以免与聚合头文件、聚合模块同名。

## 条目属性

0.2.0 起，段内可用可选键 `attributes` 为条目声明属性。每个属性引用另一个枚举段（被引用段），
条目中以被引用段的条目名给出取值，生成按枚举与按原始整数查询属性的函数：

```yaml
fault:
  type: int32
  attributes:
    level: {ref: level}      # 被引用段 level，在同一配置目录中定义
    action: {ref: action}
  items:
    - {name: DATA_STALE, value: 2101001, desc: 数据过期, level: SHUTDOWN, action: DAMP}
```

规则（违反时以非零码退出，错误信息含文件名、位置与规则编号 V1–V8）：

- `attributes` 为非空映射，属性名匹配 `^[a-z][a-z0-9_]*$`，不得为 `name`、`value`、`desc`、
  `description`、`from_int`；生成的函数名不得与同一文件中的段名或其他生成的函数名相同；
- 属性的声明只允许键 `ref`；被引用段须在配置目录中恰好由一个文件定义，不得为声明属性的段自身，
  且自身不得声明属性；
- 声明了属性的段，每个条目须给出全部属性，取值须为被引用段的条目名；不设缺省值；
- 跨文件的同名段，属性声明须相同；被去重的重复条目，属性取值也须相同；
- 被引用段在其他文件中时，只能在目录模式且给出 `--parent-namespace` 时使用（CMake 宏总是给出）；
  单文件模式下被引用段须在同一文件中。

旧版生成器遇到 `attributes` 会因未知的段键而报错，不会静默生成缺少属性的代码。
不含 `attributes` 的 YAML，生成物与 0.1.0 逐字节相同。

## 命令行用法

```bash
python3 scripts/enum_generate.py \
  --config-dir path/to/config \
  --cpp-out-root path/to/include \
  --py-out-root path/to/python \
  --parent-namespace demo_pkg
```

- `--namespace`：覆盖 YAML 中的子命名空间（单文件模式）。
- `--parent-namespace`：外层命名空间，会拼成 `<parent>::<namespace>`；
  CMake 宏里固定传 `${PROJECT_NAME}`，所以 `namespace: demo` 生成
  `demo_pkg::demo`。
- `--check`：只校验不写文件，生成物与 YAML 不一致时以非零码退出，适合放 CI。
- `--quiet`：不输出生成摘要。

单文件模式（自定义输出路径）：

```bash
python3 scripts/enum_generate.py \
  --input path/to/api_enums.yaml \
  --cpp-out path/to/include/demo_pkg/api_enums.hpp \
  --py-package-dir path/to/python/test
```

## 产物

以 `<pkg>` = 父命名空间、`<stem>` = YAML 文件名、`<ns>` = YAML 的 `namespace`：

- 头文件 `include/<pkg>/<stem>.hpp`，命名空间 `<pkg>::<ns>`；
- Python 子包 `<pkg>/<ns>/`，内含 `<stem>.py` 与 `__init__.py`，
  用法 `demo_pkg.demo.api_id.PING` 对应 `demo_pkg::demo::api_id::PING`；
- 扁平辅助 `include/<pkg>/enums.hpp` 与 `<pkg>/enums.py`，把所有 YAML 中同名段的
  条目合并成一张查表，提供 `<pkg>::<段名>_name()` / `<pkg>::<段名>_description()`：

```cpp
demo_pkg::api_id_name(1001);          // "PING"
demo_pkg::code_description(0);        // "成功"
```

```python
from demo_pkg.enums import api_id_name, code_description
```

枚举本身（`to_string`、`<段名>_from_int` 等返回具体类型的函数）仍留在各自的子命名空间，
扁平辅助只做“整数 → 字符串”的查询，不参与类型转换。

Python 侧用 `install(DIRECTORY)` 装进 `PYTHON_INSTALL_DIR`，只新增 `<pkg>/<ns>/` 子目录与
`<pkg>/enums.py`，不会覆盖 rosidl 生成的 `<pkg>/__init__.py`，两者共存于同一个包内。

`<pkg>/enums.py` 不复制枚举数据，而是 `from . import <ns1>, <ns2>, ...` 后把各子模块的
`IntEnum` 与 `<段名大写>_DESC` 合并成 `<段名大写>_NAME` / `<段名大写>_DESC` 两张表。

`include/<pkg>/enums.hpp` 同理：只 `#include "<pkg>/<stem>.hpp"`，`switch` 里用
`case static_cast<类型>(<ns>::<段名>::<名称>)` 分派到子命名空间的 `to_string()` /
`description()`，不重复写数值和文案。它是 `constexpr` 函数，include 进来只是声明，
不产生全局对象或运行时初始化开销；代价是聚合头会传递依赖所有子头文件。

C++ 每个段生成 `enum class <段名> : <type 对应的 C++ 类型>`，以及
`to_string()`、`description()`、`<段名>_from_int()`、`<段名>_name()`、
`<段名>_description()`、`to_underlying()`。便捷函数直接收原始整数，
未知值分别返回 `INVALID_*` 和 `unknown`。

生成的头文件要求 **C++17**（嵌套命名空间、`std::optional`、`std::string_view`），
CMake 宏会提供 `zotorq_enum_generated`（INTERFACE target，含 include 路径与
`cxx_std_17`），链接它即可，不要手动 `target_include_directories`。

声明了属性 `<属性>`（被引用段 `R`）的段 `<段名>`，在同一命名空间另生成：

```cpp
constexpr std::optional<::<pkg>::<ns_R>::R> <属性>_of(<段名> value) noexcept;      // 按枚举查询
constexpr std::optional<::<pkg>::<ns_R>::R> <段名>_<属性>(<类型> value) noexcept;  // 按原始整数查询
```

未定义的取值（含强制转换得到的表外枚举值）返回 `std::nullopt`；被引用段在其他文件中时，
头文件包含 `<pkg>/<stem_R>.hpp`。聚合头文件 `enums.hpp` 另有 `<pkg>::<段名>_<属性>()`，
合并各文件中的同名段。全部函数为 `constexpr`、`noexcept`。

Python 每个段生成一个 `IntEnum` 子类、`<段名大写>_DESC`、`<段名>_name()`、
`<段名>_description()`（未知值返回 `INVALID_*(value)` / `unknown`，不抛异常）。
生成的模块带 `from __future__ import annotations`，所以 `dict[int, str]` 这类
PEP 585 注解不会被求值，Python 3.7+ 都能正常导入。

声明了属性的段另生成表 `<段名大写>_<属性大写>`（整数 → 被引用段的成员）与函数
`<段名>_<属性>(value)`（未定义的取值返回 `None`），并加入子包 `__init__.py` 的导出列表；
被引用段在其他文件中时以相对导入 `from ..<ns_R> import R` 引用。聚合模块 `<pkg>/enums.py`
同样合并为 `<段名大写>_<属性大写>` 与 `<段名>_<属性>()`。

## 在 CMake 包中使用

本包是纯 CMake 包（`package.xml` 中 `build_type` 为 `cmake`），生成逻辑本身不依赖
ament 或 catkin；安装/导出通过对应构建系统的适配宏完成。

`CMakeLists.txt`（推荐：目录模式，新增 YAML 无需改动本文件）：

```cmake
find_package(zotorq_enum_generate 0.2 REQUIRED)

zotorq_enum_generate_api(
  CONFIG_DIR  ${CMAKE_CURRENT_SOURCE_DIR}/config
  OUTPUT_DIR  ${CMAKE_CURRENT_BINARY_DIR}/generated
)

# ROS 2（ament_cmake）：安装头文件/Python 包、导出 include、注册 Python 环境钩子
zotorq_enum_generate_ament_install(
  OUTPUT_DIR  ${CMAKE_CURRENT_BINARY_DIR}/generated
)

# 生成头文件需要 C++17；链接这个 INTERFACE target 即可获得 include 路径与编译标准
target_link_libraries(my_target zotorq_enum_generated)
```

ROS 1（catkin）使用 catkin 适配宏：

```cmake
find_package(zotorq_enum_generate 0.2 REQUIRED)

zotorq_enum_generate_api(
  CONFIG_DIR  ${CMAKE_CURRENT_SOURCE_DIR}/config
  OUTPUT_DIR  ${CMAKE_CURRENT_BINARY_DIR}/generated
)
zotorq_enum_generate_catkin_install(
  OUTPUT_DIR  ${CMAKE_CURRENT_BINARY_DIR}/generated
)
```

`zotorq_enum_generate_api()` 只负责生成文件并创建 `zotorq_enum_generated` target；
目录模式下，每个 `<stem>.yaml`（`namespace: foo`）会生成 `include/<pkg>/<stem>.hpp`、
Python 包 `<pkg>.foo`（`<pkg>` 为父命名空间，即包名），以及父命名空间下的 `enums.hpp` / `enums.py`。

- `zotorq_enum_generate_ament_install()`：将生成的头文件安装到 `include` 并导出，将 Python
  子包安装到 `PYTHON_INSTALL_DIR`，并注册 ament 的 Python 环境钩子。
- `zotorq_enum_generate_catkin_install()`：按与生成的 message 相同的方式放置产物——devel 空间
  复制到 `${CATKIN_DEVEL_PREFIX}/${CATKIN_GLOBAL_INCLUDE_DESTINATION}` 与
  `${CATKIN_DEVEL_PREFIX}/${CATKIN_GLOBAL_PYTHON_DESTINATION}`，install 空间安装到
  `${CATKIN_GLOBAL_INCLUDE_DESTINATION}` 与 `${CATKIN_GLOBAL_PYTHON_DESTINATION}`；
  同时设置 `ZOTORQ_ENUM_GENERATED_INCLUDE_DIR` / `ZOTORQ_ENUM_GENERATED_PYTHON_DIR`。
  该宏需在 `find_package(catkin REQUIRED ...)` 与 `catkin_package()` 之后调用
  （此时 `CATKIN_DEVEL_PREFIX` 与 `CATKIN_GLOBAL_*_DESTINATION` 已定义）。

工作区中以普通 CMake 包参与 colcon 构建时，使用方的 `package.xml` 仍可保留
`<build_depend>zotorq_enum_generate</build_depend>` 仅用于构建顺序，但 `CMakeLists.txt`
应显式 `find_package(zotorq_enum_generate 0.2 REQUIRED)`，不要再把它作为
`ament_auto_find_build_dependencies(REQUIRED ...)` 的条目。

单文件模式（需要自定义输出路径、自行安装产物时）：

```cmake
zotorq_enum_generate(
  YAML            ${CMAKE_CURRENT_SOURCE_DIR}/config/api_enums.yaml
  CPP_OUTPUT      ${CMAKE_CURRENT_SOURCE_DIR}/generated/include/demo_pkg/api_enums.hpp
  PY_PACKAGE_DIR  ${CMAKE_CURRENT_SOURCE_DIR}/generated/python/test
  NAMESPACE       demo_pkg         # 可选
)
```

`YAML` 已注册为 `CMAKE_CONFIGURE_DEPENDS`，修改 YAML 后重新构建会自动重新生成；
生成物内容未变化时不会重写文件，避免无意义的 mtime 变动。

## 测试

`test/test_enum_generate.py`（pytest，经 CTest 注册，`colcon test --packages-select zotorq_enum_generate`
或 `ctest --test-dir <build>` 运行）：

- 黄金输出：`test/data/attributes*` 的生成物与 `test/expected/attributes*` 逐字节相同；审阅生成结果后，
  可以 `ZOTORQ_ENUM_UPDATE_GOLDEN=1` 运行本测试重写这两组期望文件；
- 向后兼容：`test/data/compat/demo/` 是无业务含义的通用测试用 YAML，期望文件
  `test/expected/compat/` 由 0.1.0 的生成器（提交 `58df691`）生成，不得以新版重新生成；
- 校验规则 V1–V8 的反例、生成物以 `-std=c++17 -Wall -Wextra -Wpedantic -Werror` 编译与
  `static_assert` 核对、Python 导入、`--check`、单文件模式、重复生成不重写文件。
