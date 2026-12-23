import { existsSync, readdirSync, readFileSync } from "node:fs";
import { defineConfig } from "astro/config";
import starlight from "@astrojs/starlight";

const POSTS_DIR = "src/content/docs/posts";

// 글 파일 맨 위(frontmatter)에서 topic 값을 읽습니다.
function readTopic(file) {
  const text = readFileSync(`${POSTS_DIR}/${file}`, "utf8");
  const frontmatter = text.match(/^---\r?\n([\s\S]*?)\r?\n---/)?.[1] ?? "";
  const value = frontmatter.match(/^topic:[ \t]*(.*)$/m)?.[1] ?? "";
  return value.trim().replace(/^(["'])(.*)\1$/, "$2");
}

// 주제 목록과 글을 읽어 왼쪽 메뉴를 만듭니다. 최신 글이 위로 옵니다.
function buildSidebar() {
  const topics = JSON.parse(readFileSync("src/data/topics.json", "utf8"));
  const names = [...new Set(topics.map((t) => t.name?.trim()).filter(Boolean))];
  const groups = new Map(names.map((name) => [name, []]));
  const others = [];

  const files = existsSync(POSTS_DIR)
    ? readdirSync(POSTS_DIR).filter((f) => f.endsWith(".md")).sort().reverse()
    : [];
  for (const file of files) {
    const slug = `posts/${file.replace(/\.md$/, "")}`;
    (groups.get(readTopic(file)) ?? others).push(slug);
  }

  const sidebar = [...groups].map(([label, items]) => ({ label, items }));
  // 주제가 지워졌거나 이름이 바뀐 글도 사라지지 않게 모아 둡니다.
  if (others.length) sidebar.push({ label: "기타", items: others });
  return sidebar;
}

export default defineConfig({
  site: "https://knowledge-commit.github.io",
  integrations: [
    starlight({
      title: "Knowledge Commit",
      logo: { src: "./src/assets/logo.svg", alt: "" },
      customCss: [
        "@fontsource/ibm-plex-sans-kr/400.css",
        "@fontsource/ibm-plex-sans-kr/600.css",
        "./src/styles/theme.css",
      ],
      locales: { root: { label: "한국어", lang: "ko" } },
      // 제목 아래에 작성자를 보여주는 컴포넌트
      components:{
	  PageTitle: "./src/components/PageTitle.astro",
	  SocialIcons: "./src/components/SocialIcons.astro",
	  MarkdownContent: "./src/components/MarkdownContent.astro",
	},
      sidebar: buildSidebar(),
    }),
  ],
});
