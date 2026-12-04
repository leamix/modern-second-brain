// Шаг 1 «Модель для пересказов»: SimpleClaw по умолчанию, ключ — в связку ключей, проверка списком моделей.
import { useState } from "react";
import { api, type Check, type SetupModel } from "../api";
import { CheckResult, SavedSecret, SetupStep, type StepMark } from "./SetupParts";

export const SIMPLECLAW = "https://simple-claw.ru/v1";
const DEFAULT_MODEL = "gpt-6-luna";
const OWN = "own"; // «Свой адрес»: OpenAI-совместимый API

// Модель выбрана, и ключ есть там, где провайдер без него не работает.
export function modelReady(model: SetupModel): boolean {
  const current = model.providers.find((p) => p.base_url === model.base_url);
  return model.configured && (model.has_key || !current?.requires_key);
}

// mark считает страница: ключ сохранён, но проверка не прошла — шаг ещё не готов.
export function ModelStep({ model, mark, onSaved }: {
  model: SetupModel; mark: StepMark; onSaved: (model: SetupModel, check: Check) => void;
}) {
  const builtins = model.providers.filter((p) => !p.custom);
  const startsBuiltin = builtins.some((p) => p.base_url === model.base_url);
  const [choice, setChoice] = useState(startsBuiltin ? model.base_url : OWN);
  const [ownUrl, setOwnUrl] = useState(startsBuiltin ? "" : model.base_url);
  const [name, setName] = useState(model.model);
  const [key, setKey] = useState("");
  const [replace, setReplace] = useState(false);
  const [check, setCheck] = useState<Check | null>(null);
  const [busy, setBusy] = useState(false);

  const url = choice === OWN ? ownUrl.trim() : choice;
  const provider = model.providers.find((p) => p.base_url === url);
  const requiresKey = provider?.requires_key ?? false;
  const hasKey = provider?.has_key ?? false;
  const showInput = !hasKey || replace;
  const simple = url === SIMPLECLAW;
  const cli = url.startsWith("cli:");

  const pick = (value: string) => {
    setChoice(value);
    const next = model.providers.find((p) => p.base_url === value);
    setName(next?.model || (value === SIMPLECLAW ? DEFAULT_MODEL : ""));
    setKey("");
    setReplace(false);
    setCheck(null);
  };
  const save = async () => {
    setBusy(true);
    setCheck(null);
    try {
      const secret = key.trim();
      const result = await api.setupModel({ base_url: url, model: name.trim(), ...(secret ? { api_key: secret } : {}) });
      setCheck(result.check);
      setKey("");
      setReplace(false);
      onSaved(result.model, result.check);
    } catch (e) {
      setCheck({ ok: false, text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  };
  const canSave = !busy && !!url && !!name.trim() && (!requiresKey || hasKey || !!key.trim());

  return (
    <SetupStep n={1} id="s-model" title="Модель для пересказов" mark={mark}
      lead="Модель пересказывает записи: название, суть, ключевые слова. Без неё поиск идёт по сырому тексту, а граф — без связей.">
      {simple && (
        <div className="su-provider">
          <b>SimpleClaw</b><span>доступ к моделям за рубли и без VPN</span><span className="hint">модель {name || "—"}</span>
        </div>
      )}
      {!cli && <div className="su-field">
        <label htmlFor="mkey">Ключ API {provider?.name ?? "провайдера"}{requiresKey ? "" : " · необязательно"}</label>
        <div className="su-row">
          {showInput ? (
            <input id="mkey" className="su-inp mono grow" type="password" autoComplete="off" value={key}
              placeholder={simple ? "sk-…" : ""} onChange={(e) => setKey(e.target.value)} />
          ) : (
            <SavedSecret text="ключ сохранён в связке ключей" onReplace={() => setReplace(true)} />
          )}
          <button className="btn" id="mcheck" type="button" disabled={!canSave} onClick={save}>
            {busy ? "Проверяю…" : "Проверить"}
          </button>
        </div>
        {simple && (
          <small><a className="su-link" href="https://simple-claw.ru" target="_blank" rel="noreferrer">Где взять ключ</a></small>
        )}
      </div>
      }
      {cli && <button className="btn" type="button" disabled={!canSave} onClick={save}>{busy ? "Сохраняю…" : "Сохранить"}</button>}
      <CheckResult check={check} />
      <div className="su-privacy">
        <span aria-hidden="true">ⓘ</span>
        {cli ? (<div>Для пересказа используется авторизация выбранного CLI.</div>) : simple ? (
          <div>
            Текст записей — твоя переписка, письма, разговоры с ИИ — уходит на пересказ в SimpleClaw, а оттуда внешним
            поставщикам моделей.
            <details>
              <summary>Что именно и куда</summary>
              <ul>
                <li>Отправляется только текст записи и просьба пересказать; база остаётся на этом компьютере.</li>
                <li>Запросы SimpleClaw идут через сервер в Эстонии к поставщикам моделей.</li>
                <li>Без модели поиск работает по сырому тексту — этот шаг можно пропустить.</li>
              </ul>
            </details>
          </div>
        ) : (
          <div>Текст записей уходит на пересказ провайдеру {provider?.name ?? "по этому адресу"}; база остаётся на этом компьютере.</div>
        )}
      </div>
      <details className="su-more" open={!simple}>
        <summary>Другой провайдер</summary>
        <div className="seg su-seg" role="group" aria-label="Провайдер">
          {builtins.map((p) => (
            <button key={p.base_url} type="button" aria-pressed={choice === p.base_url} onClick={() => pick(p.base_url)}>{p.name}</button>
          ))}
          <button type="button" aria-pressed={choice === OWN} onClick={() => pick(OWN)}>Свой адрес</button>
        </div>
        {choice === OWN && (
          <div className="su-field">
            <label htmlFor="murl">Адрес API</label>
            <input id="murl" className="su-inp mono" value={ownUrl} placeholder="http://localhost:1234/v1"
              onChange={(e) => setOwnUrl(e.target.value)} />
          </div>
        )}
        <div className="su-field">
          <label htmlFor="mname">Модель</label>
          <input id="mname" className="su-inp mono" value={name} onChange={(e) => setName(e.target.value)} />
        </div>
      </details>
    </SetupStep>
  );
}
