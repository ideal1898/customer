<template>
  <router-view />
  <DiagnosticButton mode="fab" />
  <ErrorDetailDialog />
</template>

<script setup lang="ts">
import DiagnosticButton from '@/components/DiagnosticButton.vue'
import ErrorDetailDialog from '@/components/ErrorDetailDialog.vue'
</script>
