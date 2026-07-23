<template>
  <div class="diff-outline-tree">
    <div class="tree-header">
      <h3>文档结构</h3>
      <div class="filters">
        <label>
          <input type="checkbox" v-model="showAll" />
          显示全部
        </label>
      </div>
    </div>
    
    <div class="tree-content">
      <outline-node
        v-for="node in outlineNodes"
        :key="node.id"
        :node="node"
        :selected-id="selectedNodeId"
        @select="handleNodeSelect"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import OutlineNode from './OutlineNode.vue'

interface OutlineNodeData {
  id: string
  title: string
  status: 'matched' | 'inserted' | 'deleted' | 'moved' | 'renamed'
  confidence: 'high' | 'medium' | 'low'
  changeTypes?: string[]
  children?: OutlineNodeData[]
}

const props = defineProps<{
  outline: OutlineNodeData[]
  selectedNodeId?: string | null
}>()

const emit = defineEmits<{
  (e: 'select', nodeId: string): void
}>()

const showAll = ref(true)

const outlineNodes = computed(() => {
  if (showAll.value) {
    return props.outline
  }
  // Filter to show only changed nodes when unchecked
  return filterChangedNodes(props.outline)
})

function filterChangedNodes(nodes: OutlineNodeData[]): OutlineNodeData[] {
  return nodes.filter(node => {
    if (node.status !== 'matched' || (node.changeTypes && node.changeTypes.length > 0)) {
      return true
    }
    if (node.children) {
      return filterChangedNodes(node.children).length > 0
    }
    return false
  }).map(node => {
    if (node.children) {
      return {
        ...node,
        children: filterChangedNodes(node.children)
      }
    }
    return node
  })
}

function handleNodeSelect(nodeId: string) {
  emit('select', nodeId)
}
</script>

<style scoped>
.diff-outline-tree {
  height: 100%;
  display: flex;
  flex-direction: column;
  background: #f8f9fa;
  border-right: 1px solid #dee2e6;
}

.tree-header {
  padding: 16px;
  border-bottom: 1px solid #dee2e6;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.tree-header h3 {
  margin: 0;
  font-size: 16px;
  color: #343a40;
}

.filters label {
  font-size: 14px;
  color: #6c757d;
  cursor: pointer;
}

.tree-content {
  flex: 1;
  overflow-y: auto;
  padding: 8px 0;
}
</style>
