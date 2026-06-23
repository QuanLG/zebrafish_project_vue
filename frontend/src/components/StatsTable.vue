<template>
  <el-table :data="tableData" stripe size="small" border>
    <el-table-column prop="group" label="比较组" />
    <el-table-column prop="g1" label="组1" />
    <el-table-column prop="g2" label="组2" />
    <el-table-column prop="p_value" label="P值" width="90" />
    <el-table-column prop="significance" label="显著性" width="80" />
  </el-table>
</template>
<script setup>
import { computed } from 'vue'
const props = defineProps({ fieldStats: { type: Object, default: () => ({}) } })
const tableData = computed(() => {
  const rows = []
  for (const [groupStr, groups] of Object.entries(props.fieldStats)) {
    const [g1, g2] = groupStr.split(' vs ')
    rows.push({
      group: groupStr,
      g1: groups[g1] ? `${groups[g1].mean.toFixed(4)} ± ${groups[g1].sem.toFixed(4)}` : '-',
      g2: groups[g2] ? `${groups[g2].mean.toFixed(4)} ± ${groups[g2].sem.toFixed(4)}` : '-',
      p_value: groups.p_value != null ? groups.p_value.toFixed(4) : '-',
      significance: groups.significance || '-'
    })
  }
  return rows
})
</script>
