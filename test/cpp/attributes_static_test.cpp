// 生成器测试 G4：以 static_assert 核对生成的属性查询函数。
// 由 test_enum_generate.py 以 -std=c++17 -Wall -Wextra -Wpedantic -Werror 编译并运行。
#include <cstdint>
#include <optional>
#include <type_traits>

#include "demo/alpha.hpp"
#include "demo/beta.hpp"
#include "demo/enums.hpp"
#include "local.hpp"

namespace alpha = demo::alpha;
namespace common = demo::common;

// 按枚举查询
static_assert(alpha::level_of(alpha::fault::STALE) == common::level::SHUTDOWN);
static_assert(alpha::action_of(alpha::fault::SLOW) == common::action::RECORD);
// 强制转换得到的表外枚举值
static_assert(!alpha::level_of(static_cast<alpha::fault>(42)).has_value());
static_assert(!alpha::action_of(static_cast<alpha::fault>(42)).has_value());

// 按原始整数查询
static_assert(alpha::fault_level(2101001) == common::level::SHUTDOWN);
static_assert(alpha::fault_action(2107003) == common::action::RECORD);
static_assert(!alpha::fault_level(9900001).has_value());
static_assert(demo::beta::fault_action(2201001) == common::action::DAMP);

// 聚合头文件：合并各文件中的同名段
static_assert(demo::fault_level(2101001) == common::level::SHUTDOWN);
static_assert(demo::fault_level(2201001) == common::level::SHUTDOWN);
static_assert(demo::fault_action(2107003) == common::action::RECORD);
static_assert(!demo::fault_action(0).has_value());
static_assert(demo::fault_name(2201001) == "STALE");

// 返回类型为被引用段的 std::optional
static_assert(std::is_same_v<decltype(demo::fault_level(0)), std::optional<common::level>>);

// 单文件模式：被引用段在同一文件中
static_assert(local::severity_of(local::event::JAM) == local::severity::HIGH);
static_assert(local::event_severity(10) == local::severity::LOW);
static_assert(!local::event_severity(30).has_value());

// 未声明属性的段照常生成
static_assert(alpha::phase_name(0) == "IDLE");

int main()
{
  // 运行期再调用一次，确认函数同样可在运行期使用
  volatile std::int32_t code = 2101001;
  return demo::fault_level(code) == common::level::SHUTDOWN ? 0 : 1;
}
