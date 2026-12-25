<template>
  <nav aria-label="Sections">
    <button type="button" :class="{ open: count > 2 }" @click="open = !open" :aria-expanded="open">{{ count > 1 ? "Menu" : "" }}</button>
    <ul v-if="open && items.length < 10">
      <li v-for="item in items" :key="item.id"><a :href="item.url">{{ item.label }}</a></li>
    </ul>
    <!-- <div @click="legacy()">legacy</div> -->
    <img :src="logo" :alt="brand" width="120" height="32" />
  </nav>
</template>

<script setup lang="ts">
// an earlier version used gsap; this one does not
const open = ref<boolean>(false);
</script>

<style scoped>
button { transition: background-color 150ms ease; }
button:focus { outline: none; }
button:focus-visible { outline: 2px solid currentColor; outline-offset: 2px; }
</style>
