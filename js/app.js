/*
 * Кабинет покупателя — прототип на Vue 3 (глобальная сборка через CDN, без сборки).
 * Учебные данные загружаются из data/application.json (fetch).
 */
(function () {
  "use strict";

  const { createApp, ref, computed, onMounted, onBeforeUnmount } = Vue;
  const DATA_URL = "data/application.json";
  const DEFAULT_STATE = "processing";

  function stateFromHash() {
    const match = /^#state=([a-z_]+)$/.exec(window.location.hash || "");
    return match ? match[1] : DEFAULT_STATE;
  }

  createApp({
    setup() {
      // Данные приходят асинхронно из JSON; до загрузки показываем экран загрузки / ошибки.
      const data = ref(null);
      const loading = ref(true);
      const loadError = ref("");
      const stateKey = ref(stateFromHash());

      async function loadData() {
        loading.value = true;
        loadError.value = "";
        try {
          let response;
          try {
            response = await fetch(DATA_URL, { cache: "no-cache" });
          } catch (networkError) {
            throw new Error(
              "не удалось выполнить запрос — проверьте подключение к интернету или откройте страницу по HTTP, а не через file://",
            );
          }
          if (!response.ok) {
            throw new Error("сервер ответил с кодом " + response.status);
          }
          let json;
          try {
            json = await response.json();
          } catch (parseError) {
            throw new Error("файл data/application.json содержит некорректный JSON");
          }
          if (!json || !json.states || !json.items || !json.application) {
            throw new Error("файл данных имеет неожиданный формат");
          }
          data.value = json;
          normalizeStateKey();
        } catch (error) {
          loadError.value =
            error && error.message ? error.message : "неизвестная ошибка";
        } finally {
          loading.value = false;
        }
      }

      function normalizeStateKey() {
        if (!data.value) return;
        const keys = Object.keys(data.value.states);
        if (!keys.includes(stateKey.value)) {
          stateKey.value = DEFAULT_STATE;
        }
      }

      function setState(key) {
        if (!data.value || !Object.prototype.hasOwnProperty.call(data.value.states, key)) return;
        stateKey.value = key;
        // Состояние демо сохраняется в адресе — ссылкой на конкретный статус можно поделиться.
        history.replaceState(null, "", "#state=" + key);
      }

      function syncFromHash() {
        stateKey.value = stateFromHash();
        normalizeStateKey();
      }

      onMounted(() => {
        loadData();
        window.addEventListener("hashchange", syncFromHash);
      });
      onBeforeUnmount(() => window.removeEventListener("hashchange", syncFromHash));

      const state = computed(() => {
        if (!data.value) return null;
        return data.value.states[stateKey.value] || data.value.states[DEFAULT_STATE];
      });

      const stateList = computed(() => {
        if (!data.value) return [];
        return Object.keys(data.value.states).map((key) => ({
          key,
          label: data.value.states[key].label,
          short: data.value.states[key].short,
        }));
      });

      /*
       * Позиции заявки в разрезе выбранного состояния:
       * received   -> ничего не подобрано;
       * processing -> подобраны позиции с matchedInPartial;
       * full       -> подобраны все позиции.
       */
      const rows = computed(() => {
        if (!data.value || !state.value) return [];
        const mode = state.value.matchedMode;
        return data.value.items.map((item) => {
          const matched =
            mode === "full" ||
            (mode === "partial" && item.matchedInPartial === true);
          return {
            ...item,
            matched,
            sum: matched ? Math.round(item.price * item.qty * 100) / 100 : null,
            statusLabel: matched
              ? "Подобрано"
              : mode === "received"
                ? "Ожидает обработки"
                : "Ожидает подбора",
            pendingNote:
              mode === "received"
                ? "Заявка принята и ждёт начала обработки. Цена и срок появятся, когда менеджер начнёт подбор."
                : "Подбираем товар у поставщиков. Цена и срок отгрузки появятся после подбора — позиция не включена в итог.",
          };
        });
      });

      const matchedRows = computed(() => rows.value.filter((r) => r.matched));
      const pendingRows = computed(() => rows.value.filter((r) => !r.matched));
      const matchedCount = computed(() => matchedRows.value.length);
      const totalCount = computed(() => rows.value.length);
      const total = computed(() =>
        matchedRows.value.reduce((sum, r) => sum + r.sum, 0),
      );
      const hasTotal = computed(() => matchedCount.value > 0);
      const progressPct = computed(() =>
        totalCount.value ? Math.round((matchedCount.value / totalCount.value) * 100) : 0,
      );
      const pendingCount = computed(() => pendingRows.value.length);

      const summaryLabel = computed(() => {
        if (!state.value) return "";
        const mode = state.value.matchedMode;
        if (mode === "none") return "Итог не рассчитан";
        if (mode === "partial") return "Итог по оценённым позициям";
        return state.value.payment === "awaiting" ? "Итого к оплате" : "Итого по заявке";
      });

      const summaryNote = computed(() => {
        if (!state.value) return "";
        const mode = state.value.matchedMode;
        if (mode === "none") {
          return "Сумма появится, когда менеджер начнёт подбор товаров.";
        }
        if (mode === "partial") {
          return "Предварительный итог по 9 из 10 позиций. После подбора оставшейся позиции сумма будет пересчитана и может измениться.";
        }
        if (state.value.payment === "awaiting") {
          return "Итог зафиксирован: все 10 позиций подобраны и оценены.";
        }
        return "Все 10 позиций подобраны и включены в сумму.";
      });

      const totalNote = computed(() => {
        if (!state.value) return "";
        const mode = state.value.matchedMode;
        if (mode === "none") {
          return "Сумма пока не рассчитана: ни одна позиция ещё не подобрана. Итог появится, когда начнётся подбор товаров.";
        }
        if (mode === "partial") {
          return "Итог предварительный и может измениться. В него включены только 9 подобранных позиций; стоимость оставшейся позиции № 10 появится после подбора.";
        }
        if (state.value.payment === "awaiting") {
          return "Итог окончательный: все 10 позиций подобраны и включены в сумму. После оплаты состав и сумма не изменятся.";
        }
        return "Все 10 позиций подобраны и включены в итог. Сумма зафиксирована на момент оплаты 20.12.2026.";
      });

      const timeline = computed(() => {
        if (!data.value || !state.value) return [];
        return data.value.stages.map((stage, index) => {
          const status =
            index < state.value.stageIndex
              ? "done"
              : index === state.value.stageIndex
                ? "current"
                : "upcoming";
          return { ...stage, index, status };
        });
      });

      const paymentBadge = computed(() => {
        if (!state.value) return { label: "", cls: "", dot: "" };
        switch (state.value.payment) {
          case "awaiting":
            return {
              label: state.value.paymentLabel,
              cls: "bg-amber-100 text-amber-900 ring-amber-500/30",
              dot: "bg-amber-500",
            };
          case "paid":
            return {
              label: state.value.paymentLabel,
              cls: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
              dot: "bg-emerald-500",
            };
          default:
            return {
              label: state.value.paymentLabel,
              cls: "bg-ink/5 text-ink/60 ring-ink/10",
              dot: "bg-ink/30",
            };
        }
      });

      const paymentSteps = computed(() => {
        if (!state.value) return [];
        const p = state.value.payment;
        return [
          {
            title: p === "not_issued" ? "Счёт не сформирован" : "Счёт сформирован",
            status: p === "not_issued" ? "upcoming" : "done",
          },
          {
            title: "Ожидает оплаты",
            status:
              p === "awaiting" ? "current" : p === "paid" ? "done" : "upcoming",
          },
          {
            title: "Оплачено",
            status: p === "paid" ? "done" : "upcoming",
          },
        ];
      });

      const invoiceInfo = computed(() => {
        if (!data.value || !state.value) return null;
        const kind = state.value.invoice;
        if (!kind) return null;
        const base = {
          number: data.value.invoice.number,
          date: data.value.invoice.date,
          dueDate: data.value.invoice.dueDate,
          isPreliminary: kind === "preliminary",
        };
        if (kind === "preliminary") {
          return {
            ...base,
            url: data.value.invoice.preliminaryFile,
            fileName: "invoice-preliminary.pdf",
            button: "Скачать предварительный счёт",
            subtitle: `Предварительный счёт ${data.value.invoice.number} от ${data.value.invoice.date}`,
          };
        }
        const paidSuffix = state.value.payment === "paid" ? " · оплачен" : "";
        return {
          ...base,
          url: data.value.invoice.fullFile,
          fileName: "invoice-final.pdf",
          button: "Скачать счёт PDF",
          subtitle: `Счёт ${data.value.invoice.number} от ${data.value.invoice.date}${paidSuffix}`,
        };
      });

      const moneyFmtCache = new Map();
      function fmtMoney(value) {
        if (value === null || value === undefined) return "—";
        const decimals = Number.isInteger(value) ? 0 : 2;
        if (!moneyFmtCache.has(decimals)) {
          moneyFmtCache.set(
            decimals,
            new Intl.NumberFormat("ru-RU", {
              minimumFractionDigits: decimals,
              maximumFractionDigits: decimals,
            }),
          );
        }
        return moneyFmtCache.get(decimals).format(value) + " ₽";
      }

      return {
        data,
        loading,
        loadError,
        loadData,
        stateKey,
        state,
        stateList,
        setState,
        rows,
        matchedRows,
        pendingRows,
        matchedCount,
        totalCount,
        pendingCount,
        total,
        hasTotal,
        progressPct,
        summaryLabel,
        summaryNote,
        totalNote,
        timeline,
        paymentBadge,
        paymentSteps,
        invoiceInfo,
        fmtMoney,
      };
    },
  }).mount("#app");
})();
