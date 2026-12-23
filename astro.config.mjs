import { defineConfig } from "astro/config";
import starlight from "@astrojs/starlight";

export default defineConfig({
  site: "https://knowledge-commit.github.io",
  integrations: [
    starlight({
      title: "Knowledge Commit",
      locales: { root: { label: "한국어", lang: "ko" } },
      // 제목 아래에 작성자를 보여주는 컴포넌트
      components: { PageTitle: "./src/components/PageTitle.astro" },
      // 주제를 추가하면 .pages.yml에도 같은 폴더를 추가하세요.
      sidebar: [
        { label: "포렌식", items: [{ autogenerate: { directory: "forensic" } }] },
        { label: "Python", items: [{ autogenerate: { directory: "python" } }] },
        { label: "자유 주제", items: [{ autogenerate: { directory: "free" } }] },
      ],
    }),
  ],
});
