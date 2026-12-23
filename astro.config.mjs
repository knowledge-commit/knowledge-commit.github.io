import { existsSync, readdirSync, readFileSync } from "node:fs";
import { defineConfig } from "astro/config";
import starlight from "@astrojs/starlight";

const POSTS_DIR = "src/content/docs/posts";

const readJson = (path) => JSON.parse(readFileSync(path, "utf8"));

// 글 파일 맨 위(frontmatter)에서 주제와 하위 그룹을 읽습니다.
function readPost(file) {
  const text = readFileSync(`${POSTS_DIR}/${file}`, "utf8");
  const frontmatter = text.match(/^---\r?\n([\s\S]*?)\r?\n---/)?.[1] ?? "";
  const read = (key) =>
    (frontmatter.match(new RegExp(`^${key}:[ \\t]*(.*)$`, "m"))?.[1] ?? "")
      .trim()
      .replace(/^(["'])(.*)\1$/, "$2");
  return {
    slug: `posts/${file.replace(/\.md$/, "")}`,
    topic: read("topic"),
    group: read("group"),
    isArchive: file.startsWith("archive-"),
  };
}

// 일주일이 지나 월별로 합쳐진 뉴스는 맨 아래 "지난 뉴스"에 접어 둡니다.
function toItems(posts, middle = []) {
  const archives = posts.filter((p) => p.isArchive).map((p) => p.slug);
  return [
    ...posts.filter((p) => !p.isArchive).map((p) => p.slug),
    ...middle,
    ...(archives.length ? [{ label: "지난 뉴스", collapsed: true, items: archives }] : []),
  ];
}

// 주제, 하위 그룹, 글을 읽어 왼쪽 메뉴를 만듭니다. 최신 글이 위로 옵니다.
function buildSidebar() {
  const topics = [...new Set(readJson("src/data/topics.json").map((t) => t.name?.trim()).filter(Boolean))];
  const groups = readJson("src/data/groups.json");
  const files = existsSync(POSTS_DIR)
    ? readdirSync(POSTS_DIR).filter((f) => f.endsWith(".md")).sort().reverse()
    : [];
  const posts = files.map(readPost);

  const sidebar = topics.map((topic) => {
    const mine = posts.filter((p) => p.topic === topic);
    const names = [...new Set(groups.filter((g) => g.topic === topic).map((g) => g.name?.trim()).filter(Boolean))];
    return {
      label: topic,
      items: toItems(
        mine.filter((p) => !names.includes(p.group)),
        names.map((name) => ({
          label: name,
          collapsed: true,
          items: toItems(mine.filter((p) => p.group === name)),
        })),
      ),
    };
  });
  // 주제가 지워졌거나 이름이 바뀐 글도 사라지지 않게 모아 둡니다.
  const others = posts.filter((p) => !topics.includes(p.topic));
  if (others.length) sidebar.push({ label: "기타", items: toItems(others) });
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
