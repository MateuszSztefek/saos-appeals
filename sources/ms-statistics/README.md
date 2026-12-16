# Ministry of Justice statistics

Yearly reports of the Polish Ministry of Justice on the caseload of common courts,
published at [isws.ms.gov.pl](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/)
(Informator Statystyczny Wymiaru Sprawiedliwości, "Opracowania jednoroczne"). They are official
documents, kept here unchanged because every publication rate in
[docs/saos-jakosc-zrodla.md](../../docs/saos-jakosc-zrodla.md) uses them as the denominator.

`uv run saos-ms-statistics` reads these files and writes the tables in
[results/ms-statistics/](../../results/ms-statistics/); the method is described in
[src/saos_appeals/ms_statistics.py](../../src/saos_appeals/ms_statistics.py).

- `ewid_<year>.pdf`: "Ewidencja spraw według działów prawa i instancyjności", cases received,
  resolved and pending per repertory, for the named year and the year before. The 2019 edition
  covers the first halves of 2018 and 2019. Editions from 2016 on also say how many of the
  resolved cases ended with a decision on the merits (table IIA).
- `stab_<year>.pdf`: "Stabilność załatwiania spraw", appeals resolved and appeals dismissed per
  repertory. The 2022 edition gives totals per appeal region instead of per repertory.

The series has gaps that come from the site, checked on 2026-12-16: it has no yearly page for
2020, 2021 and 2024, its 2022 page offers only the regional stability report, its 2012 page has
no stability report, and for 2019 the caseload report exists only as the half-year edition.

The files were downloaded on 2026-11-29; on 2026-12-16 the site still served byte-identical
copies.

| File | Title on the site | SHA-256 |
|---|---|---|
| `ewid_2012.pdf` | [Cz. II Ewidencja spraw w sądach powszechnych według działów prawa i instancyjności w 2011 i 2012 roku](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2012/download,2502,1.html) | `0b406e1d0cade0945061f0679c011ef40c705859224e47f69d524f6b67dd9dde` |
| `ewid_2013.pdf` | [Ewidencja spraw w sądach powszechnych według działów prawa i instancyjności w 2012 i 2013 roku](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2013/download,2651,4.html) | `38ef1ee721801754046fd1622b7896ff27c7cd4842c13a5cc1c6ff75c294803d` |
| `ewid_2014.pdf` | [Ewidencja spraw w sądach powszechnych według działów prawa i instancyjności za rok 2014](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2014/download,2834,8.html) | `f57c4f0d01c5a8900ad29e0658619f803fc974d02198cbb7ff7733584fa78c7c` |
| `ewid_2015.pdf` | [Ewidencja spraw w sądach powszechnych według działów prawa i instancyjności za rok 2015](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2015/download,3169,1.html) | `98265e2037c733238f4c0523c4a8aef2c108d05abcbb59932f3b5a1ff2a3b76b` |
| `ewid_2016.pdf` | [Ewidencja spraw w sądach powszechnych według działów prawa i instancyjności za 2016 r.](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2016/download,3369,0.html) | `0625a39c075f7c82f5473ee05deae3722b576c38c7d62c23511c9571158896a8` |
| `ewid_2017.pdf` | [Ewidencja spraw w sądach powszechnych według działów prawa i instancyjności w 2017 r.](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2017/download,3560,0.html) | `1042abfcf060ff008c9df2e574927ccbb7dcaac485a8965f32b0b5f7605f9d98` |
| `ewid_2018.pdf` | [Ewidencja spraw według działów prawa i instancyjności w 2018 roku](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2018/download,3787,0.html) | `79c282d743c32e201313f9bdc7bc6d0829a939d09aa84d2509fb5bd2e99d8169` |
| `ewid_2019.pdf` | [Ewidencja spraw w sądach powszechnych według działów prawa i instancyjności w I p. 2019 r.](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2019/download,3823,0.html) | `c9973a3de412e433bfb02284e19409af0c7d00da0a00fb139811b5cbb90f3353` |
| `ewid_2023.pdf` | [Ewidencja spraw wg działów prawa i instancyjności w sądach powszechnych w 2023 roku](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2023/download,3858,0.html) | `7043608199959d2daa7fbe69d8f662d772ebfb6ddedc7ab47a4ea3bca875e630` |
| `ewid_2025.pdf` | [Ewidencja spraw według działów prawa i instancyjności w sądach powszechnych w 2025 roku](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2025/download,3889,0.html) | `b36b788e4baab5991c2a550953f61f3a2eaa20cef2ec9d6fc456ebb4c8b11176` |
| `stab_2013.pdf` | [Stabilność załatwiania spraw 2013](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2013/download,2651,7.html) | `583bb451fa408e34b2f12513c072a6616babb5e480c715b3c867ab6e9153729b` |
| `stab_2014.pdf` | [Stabilność załatwiania spraw 2014](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2014/download,2834,11.html) | `d556594be43c6dab66035b900a288a580dd869c3159f20a88dc2199db56a7a3e` |
| `stab_2015.pdf` | [Stabilność załatwiania spraw 2015](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2015/download,3169,7.html) | `45a40f8c5ec54fbca2ae89e6e0f14315eeaafa5e9ff8238079a83d0f510ed63f` |
| `stab_2016.pdf` | [Stabilność załatwiania spraw w 2016 r.](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2016/download,3369,4.html) | `a6a17e286d226e701cdbb653232cbda0bded6824d7b508b8da2048530be69b21` |
| `stab_2017.pdf` | [Stabilność załatwiania spraw w 2017 roku](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2017/download,3560,7.html) | `c2e2a378cc2758e0a9ea8f61b625daf4dc2ae55fdc857b138cb873e28a958585` |
| `stab_2018.pdf` | [Stabilność załatwiania spraw w 2018 roku](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2018/download,3787,7.html) | `d01c32703a964595de94fe6969e18f141b1aed278ed25080e85d3938725402b2` |
| `stab_2019.pdf` | [Stabilność załatwiania spraw w 2019 roku](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2019/download,3829,2.html) | `45b00a6e410b683e5c4f0799925feb161f51435d6590a33167af12dbd75203b3` |
| `stab_2022.pdf` | [Wskaźnik stabilności spraw apelacyjnych w 2022 roku](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2022/download,3840,2.html) | `e0473cb03bee36d4513f44379252cfc1e48c5298f35d36ad10714935eadfb31c` |
| `stab_2023.pdf` | [Stabilność załatwiania spraw apelacyjnych i zażaleniowych w sądach powszechnych w 2023 roku](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2023/download,3858,6.html) | `78316f385a872bb1e812723c663e9bee8b6bcf8b60a07d2f49e4a1af05b42414` |
| `stab_2025.pdf` | [Stabilność załatwiania spraw apelacyjnych i zażaleniowych w sądach powszechnych w 2025 roku](https://isws.ms.gov.pl/pl/baza-statystyczna/opracowania-jednoroczne-w-tym-pliki-dostepne-cyfrowo/rok-2025/download,3889,6.html) | `493036344056be09d10b04ecedaa2723fdb3853d18dfbdeabdb7db0a374ee918` |
