import topics from "./data/topics.json";

// 주제마다 색 하나를 정합니다. 색은 src/styles/theme.css의 --lane-1 ~ --lane-6입니다.
export const topicNames = topics.map((t) => t.name);
export const laneOf = (topic?: string | null) => topicNames.indexOf(topic ?? "");
export const laneColor = (lane: number) =>
  lane < 0 ? "var(--sl-color-gray-3)" : `var(--lane-${(lane % 6) + 1})`;

// 파일 이름(UTC 기준 작성 시각)을 한국 날짜로 바꿉니다.
export function postDate(id: string) {
  const m = id.match(/(\d{4})-(\d{2})-(\d{2})-(\d{2})(\d{2})(\d{2})$/);
  if (!m) return "";
  const [y, mo, d, h, mi, s] = m.slice(1).map(Number);
  return new Intl.DateTimeFormat("ko-KR", {
    dateStyle: "long",
    timeZone: "Asia/Seoul",
  }).format(Date.UTC(y, mo - 1, d, h, mi, s));
}
