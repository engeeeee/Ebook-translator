<template>
  <div class="app">
    <nav class="navbar">
      <div class="container navbar-content">
        <router-link to="/" class="navbar-brand">
          <span class="navbar-logo">📚</span>
          <span>Ebook Translator</span>
        </router-link>
        <div class="navbar-nav">
          <router-link to="/" class="nav-link">Home</router-link>
        </div>
      </div>
    </nav>
    
    <main class="main-content">
      <router-view />
    </main>
    
    <footer class="footer">
      <div class="container text-center text-muted">
        <p>Ebook Translator - AI-Powered Chinese to English Translation</p>
      </div>
    </footer>
  </div>
</template>

<script setup>
// App level setup if needed
</script>

<style scoped>
.app {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.main-content {
  flex: 1;
}

.footer {
  padding: 24px 0;
  border-top: 1px solid var(--border);
  margin-top: auto;
}
</style>
