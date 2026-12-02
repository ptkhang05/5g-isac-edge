#pragma once
#include <cmath>

namespace motion_guard {
constexpr unsigned long kCommandTimeoutMs = 1000;

inline bool may_move(bool connected, bool allowed, unsigned long age_ms, float distance_cm) {
  return connected && allowed && age_ms <= kCommandTimeoutMs
      && std::isfinite(distance_cm) && distance_cm > 20.0f;
}
}
