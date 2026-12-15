<template>
  <main class="grid min-h-dvh place-items-center px-5 py-10">
    <section
      aria-labelledby="title"
      class="w-full max-w-xl overflow-hidden rounded-t-[48%_22%] border border-pine/25 bg-[#fffdf7] pb-10 text-center shadow-xl shadow-pine/5"
    >
      <img src="../assets/ridge.svg" alt="" width="640" height="254" class="w-full" />
      <p class="mt-8 font-serif text-sm tracking-[.15em] text-muted">MHWildsCraftBook</p>
      <h1 id="title" class="my-3 pl-[.2em] font-serif text-3xl font-semibold tracking-[.2em] text-pine sm:text-4xl">
        調合図鑑
      </h1>
      <div class="mx-auto my-6 flex w-28 items-center gap-3 text-[#ad8439]" aria-hidden="true">
        <span class="h-px grow bg-current"></span>
        <span class="size-2 rotate-45 bg-current"></span>
        <span class="h-px grow bg-current"></span>
      </div>
      <p role="status" class="inline-flex items-center gap-2 text-pine">
        <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
          <circle cx="10" cy="10" r="10" fill="#e8f0e5" />
          <path d="m5 10 3.5 3.5L15 6.5" stroke="currentColor" stroke-width="2" />
        </svg>
        画面が起動しました
      </p>
    </section>
  </main>
</template>
