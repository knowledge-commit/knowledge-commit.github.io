// 구글 드라이브 스크립트와 주고받는 부분입니다. 댓글과 파일 올리기가 함께 씁니다.
export const MESSAGES: Record<string, string> = {
  wrong_code: "암호가 맞지 않습니다. 다시 확인해 주세요.",
  too_many: "틀린 암호가 너무 많이 들어왔습니다. 10분 뒤에 다시 해 주세요.",
  no_code: "아직 암호가 설정되지 않았습니다. 블로그 관리자에게 알려 주세요.",
  invalid: "입력한 내용을 확인해 주세요. 닉네임은 20자, 댓글은 2,000자까지입니다.",
  too_big: "파일 하나는 500MB까지 올릴 수 있습니다.",
  full: "첨부파일 공간이 가득 찼습니다. 블로그 관리자에게 알려 주세요.",
  not_mine: "댓글을 쓴 브라우저에서만 지울 수 있습니다.",
  expired: "올리던 시간이 너무 오래됐습니다. 처음부터 다시 올려 주세요.",
};

// 브라우저 저장소를 못 쓰는 환경에서도 댓글은 쓸 수 있게 합니다.
export const store = {
  get<T>(key: string, fallback: T): T {
    try {
      return JSON.parse(localStorage.getItem(`kc-${key}`) ?? "null") ?? fallback;
    } catch {
      return fallback;
    }
  },
  set(key: string, value: unknown) {
    try {
      localStorage.setItem(`kc-${key}`, JSON.stringify(value));
    } catch {}
  },
};

export async function get(url: string, params: Record<string, string>) {
  const response = await fetch(`${url}?${new URLSearchParams(params)}`);
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

// text/plain으로 보내야 Apps Script가 다른 사이트의 요청을 받아 줍니다.
export async function send(url: string, body: Record<string, unknown>) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "text/plain;charset=utf-8" },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

// 닉네임과 암호를 한 번 넣으면 다음부터는 입력칸을 숨깁니다.
export function setupWho(form: HTMLFormElement) {
  const name = form.querySelector<HTMLInputElement>("[name=name]")!;
  const code = form.querySelector<HTMLInputElement>("[name=code]")!;
  const who = form.querySelector<HTMLElement>(".who")!;
  const me = form.querySelector<HTMLElement>(".me")!;
  const show = (edit = false) => {
    const saved = store.get("me", { name: "", code: "" });
    name.value = saved.name;
    code.value = saved.code;
    const known = Boolean(saved.name && saved.code) && !edit;
    who.hidden = known;
    me.hidden = !known;
    me.querySelector("span")!.textContent = `${saved.name} 이름으로 씁니다.`;
  };
  me.querySelector("button")!.addEventListener("click", () => {
    show(true);
    name.focus();
  });
  show();
  return {
    read: () => ({ name: name.value.trim(), code: code.value.trim() }),
    remember() {
      store.set("me", this.read());
      show();
    },
    wrongCode() {
      who.hidden = false;
      me.hidden = true;
      code.value = "";
      code.focus();
    },
  };
}
