<script lang="ts">
  import { onMount } from "svelte";
  let count = 0;
  let src = "a.png";
</script>

{#if count < 3}
  <button type="button" on:click={() => count++} class:big={count > 1}>Add one ({count})</button>
{:else}
  <img {src} alt="Done" width="24" height="24" />
{/if}

<style>
  button { min-height: 44px; }
</style>
