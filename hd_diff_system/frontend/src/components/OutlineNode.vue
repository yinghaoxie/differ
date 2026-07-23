<template>
  <div 
    class="outline-node"
    :class="[
      'level-' + node.level,
      { selected: selectedId === node.id },
      { 'has-changes': hasChanges }
    ]"
    @click="handleClick"
  >
    <div class="node-indent" :style="{ width: (node.level - 1) * 20 + 'px' }"></div>
    
    <div class="node-icon">
      <span v-if="node.children && node.children.length > 0" class="folder-icon">📁</span>
      <span v-else class="file-icon">📄</span>
    </div>
    
    <div class="node-content">
      <span class="node-title" :class="statusClass">
        {{ node.title }}
      </span>
      
      <div class="node-badges">
        <span 
          v-for="type in node.changeTypes" 
          :key="type"
          class="badge"
          :class="'badge-' + type"
        >
          {{ getBadgeLabel(type) }}
        </span>
        
        <span 
          v-if="node.confidence === 'low'" 
          class="badge badge-warning"
          title="低置信度匹配"
        >
          ⚠️
        </span>
      </div>
    </div>
  </div>
  
  <!-- Recursive rendering for children -->
  <outline-node
    v-for="child in node.children"
    :key="child.id"
    :node="child"
    :selected-id="selectedId"
    @select="$emit('select', $event)"
  />
</template>

<script setup lang="ts">
import { computed } from 'vue'

interface OutlineNodeData {
  id: string
  title: string
  status: 'matched' | 'inserted' | 'deleted' | 'moved' | 'renamed'
  confidence: 'high' | 'medium' | 'low'
  changeTypes?: string[]
  level: number
  children?: OutlineNodeData[]
}

const props = defineProps<{
  node: OutlineNodeData
  selectedId?: string | null
}>()

const emit = defineEmits<{
  (e: 'select', nodeId: string): void
}>()

const hasChanges = computed(() => {
  return props.node.status !== 'matched' || 
         (props.node.changeTypes && props.node.changeTypes.length > 0)
})

const statusClass = computed(() => {
  const statusMap: Record<string, string> = {
    'matched': 'status-matched',
    'inserted': 'status-inserted',
    'deleted': 'status-deleted',
    'moved': 'status-moved',
    'renamed': 'status-renamed'
  }
  return statusMap[props.node.status] || ''
})

function getBadgeLabel(type: string): string {
  const labels: Record<string, string> = {
    'title': '标题修改',
    'content': '内容修改',
    'moved': '移动',
    'order': '顺序调整',
    'number': '编号变化'
  }
  return labels[type] || type
}

function handleClick() {
  emit('select', props.node.id)
}
</script>

<style scoped>
.outline-node {
  display: flex;
  align-items: center;
  padding: 8px 12px;
  cursor: pointer;
  transition: background-color 0.2s;
  font-size: 14px;
}

.outline-node:hover {
  background-color: #e9ecef;
}

.outline-node.selected {
  background-color: #d4edda;
  border-left: 3px solid #28a745;
}

.node-indent {
  flex-shrink: 0;
}

.node-icon {
  margin-right: 8px;
  font-size: 16px;
}

.node-content {
  flex: 1;
  display: flex;
  justify-content: space-between;
  align-items: center;
  min-width: 0;
}

.node-title {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  padding: 2px 6px;
  border-radius: 4px;
}

.status-inserted {
  color: #28a745;
  background-color: #d4edda;
}

.status-deleted {
  color: #dc3545;
  text-decoration: line-through;
  background-color: #f8d7da;
}

.status-moved {
  color: #fd7e14;
  background-color: #fff3cd;
}

.status-renamed {
  color: #17a2b8;
  background-color: #d1ecf1;
}

.status-matched {
  color: #6c757d;
}

.node-badges {
  display: flex;
  gap: 4px;
  flex-shrink: 0;
  margin-left: 8px;
}

.badge {
  font-size: 10px;
  padding: 2px 6px;
  border-radius: 10px;
  background-color: #e9ecef;
  color: #495057;
}

.badge-title {
  background-color: #d1ecf1;
  color: #0c5460;
}

.badge-content {
  background-color: #d4edda;
  color: #155724;
}

.badge-moved {
  background-color: #fff3cd;
  color: #856404;
}

.badge-warning {
  background-color: #f8d7da;
  color: #721c24;
}

.has-changes .node-title {
  font-weight: 500;
}
</style>
