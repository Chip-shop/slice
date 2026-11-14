#pragma once

#include <algorithm>
#include <cmath>
#include <string>

namespace adaptive_pool {
constexpr double GiB = 1073741824.0;
struct State {
  int active = 0, current = 1, maximum = 24, initial = 4;
  double pool = 192 * GiB, reserve = 30 * GiB, available = 0;
  double used = 0, committed = 0, next = 22 * GiB;
  double cpu = 0, hostCpu = 0, physicalCpus = 32, targetCpus = 24;
  double startupCpu = 0;
  bool nextKnown = false, exclusive = false, pending = true;
};
struct Decision { int workers; std::string reason; };

// Limits admissions only. Lowering this ceiling never kills a running Job.
inline Decision decide(const State &s) {
  if(s.exclusive) return {1, "exclusive pool-OOM retry"};
  if(!s.pending) return {std::max(1, s.active), "drain current priority"};
  const double headroom = std::min(8 * GiB, s.pool * .05);
  const double committed = std::max(s.used, s.committed);
  const double futureGrowth = committed - s.used;
  const double room = std::min(s.pool - headroom - committed,
                               s.available - s.reserve - futureGrowth);
  const double externalCpu = std::max(0.0, s.hostCpu - s.cpu);
  const double cpuBudget = std::max(0.0, std::min(s.targetCpus,
                                                s.physicalCpus - externalCpu - 2));
  const double occupiedCpu = s.cpu + s.startupCpu;
  // Reserve two CPUs for each new Job until the next sample observes it.
  const int cpuSlots = static_cast<int>(std::floor((cpuBudget - occupiedCpu) / 2));
  const int memorySlots = static_cast<int>(std::floor(room / std::max(1.0, s.next)));
  int ceiling = std::min({s.maximum, s.active + cpuSlots,
                         s.active + memorySlots});
  std::string reason = memorySlots <= cpuSlots ? "memory reservation" : "CPU headroom";
  if(!s.nextKnown && ceiling > s.initial) {
    ceiling = s.initial;
    reason = "unmeasured target warm-up";
  }
  // At most one extra slot per sampling interval, even after idle periods.
  const int workers = std::max(1, std::min(ceiling, s.current + 1));
  if(workers > s.current) reason = "headroom: add one slot";
  return {workers, reason};
}
} // namespace adaptive_pool
