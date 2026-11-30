# References (verified)

Grouped by the part of the paper they support. Each entry was checked against the publisher or an index (ACL Anthology, DOI, PubMed, DBLP). Where a volume, page range or DOI could not be confirmed it is left out rather than guessed.

## Misinformation and how it spreads
1. Vosoughi, S., Roy, D., & Aral, S. (2018). The spread of true and false news online. *Science*, 359(6380), 1146–1151. https://doi.org/10.1126/science.aap9559. Falsehood spread farther and faster than truth on Twitter, most strongly for political news. *Use:* motivation; why political events matter.
2. Shu, K., Sliva, A., Wang, S., Tang, J., & Liu, H. (2017). Fake news detection on social media: A data mining perspective. *SIGKDD Explorations*, 19(1), 22–36. https://arxiv.org/abs/1708.01967. Survey of detection methods and datasets. *Use:* positions our work as descriptive rather than detection.

## Misinformation in India
3. Resende, G., Melo, P., Sousa, H., Messias, J., Vasconcelos, M., Almeida, J., & Benevenuto, F. (2019). (Mis)information dissemination in WhatsApp: Gathering, analyzing and countermeasures. *Proceedings of The Web Conference (WWW '19)*, 818–828. https://doi.org/10.1145/3308558.3313688. *Use:* misinformation around major social events (Brazil, India).
4. Garimella, K., & Eckles, D. (2020). Images and misinformation in political groups: Evidence from WhatsApp in India. *Harvard Kennedy School Misinformation Review*, 1(5). https://doi.org/10.37016/mr-2020-030. Finds three main types of image misinformation (out of context, photoshopped, memes) before the 2019 election. *Use:* directly supports our finding that out-of-context media dominates (H2).
5. Akbar, S. Z., Panda, A., Kukreti, D., Meena, A., & Pal, J. (2020). Misinformation as a window into prejudice: COVID-19 and the information environment in India. *Proceedings of the ACM on Human-Computer Interaction*, 4(CSCW3), Article 249. https://doi.org/10.1145/3432948. Analyses misinformation debunked by Indian fact-checkers (Alt News, BOOM, etc.). *Use:* closest prior design, using fact-checks as the record of misinformation.
6. Badrinathan, S. (2021). Educative interventions to combat misinformation: Evidence from a field experiment in India. *American Political Science Review*, 115(4), 1325–1341. https://doi.org/10.1017/S0003055421000459. *Use:* resilience of political misinformation in India; motivated reasoning.
7. Kazemi, A., Garimella, K., Gaffney, D., & Hale, S. A. (2021). Claim matching beyond English to scale global fact-checking. *Proceedings of ACL-IJCNLP 2021*, 4504–4517. https://doi.org/10.18653/v1/2021.acl-long.347. *Use:* multilingual (Hindi/English) duplicates of the same claim, which motivates our near-duplicate merging.

## Fact-checking
8. Graves, L., & Amazeen, M. A. (2019). Fact-checking as idea and practice in journalism. *Oxford Research Encyclopedia of Communication*. https://doi.org/10.1093/acrefore/9780190228613.013.808. *Use:* fact-checkers select which claims to check, so fact-checks are not a census (limitation).
9. Walter, N., Cohen, J., Holbert, R. L., & Morag, Y. (2020). Fact-checking: A meta-analysis of what works and for whom. *Political Communication*, 37(3), 350–375. *Use:* fact-checks have modest effects on beliefs, attenuated by ideology (context for H4).

## YouTube comments and sentiment
10. Thelwall, M. (2018). Social media analytics for YouTube comments: Potential and limitations. *International Journal of Social Research Methodology* (published online 21 Sep 2017). *Use:* methodology and limits of mining YouTube comments.
11. Hutto, C. J., & Gilbert, E. (2014). VADER: A parsimonious rule-based model for sentiment analysis of social media text. *Proceedings of ICWSM*, 8(1), 216–225. https://doi.org/10.1609/icwsm.v8i1.14550. *Use:* lexicon baseline.
12. Loureiro, D., Barbieri, F., Neves, L., Espinosa Anke, L., & Camacho-Collados, J. (2022). TimeLMs: Diachronic language models from Twitter. *Proceedings of ACL 2022: System Demonstrations*, 251–260. https://doi.org/10.18653/v1/2022.acl-demo.25. *Use:* source of the `twitter-roberta-base-sentiment-latest` model.
13. Patwa, P., Aguilar, G., Kar, S., Pandey, S., PYKL, S., Gambäck, B., Chakraborty, T., Solorio, T., & Das, A. (2020). SemEval-2020 Task 9: Overview of sentiment analysis of code-mixed tweets. *Proceedings of SemEval-2020*, 774–790. https://doi.org/10.18653/v1/2020.semeval-1.100. *Use:* Hinglish sentiment is a distinct, harder task (limitation / future work).
14. Gilardi, F., Alizadeh, M., & Kubli, M. (2023). ChatGPT outperforms crowd workers for text-annotation tasks. *PNAS*, 120(30), e2305016120. https://doi.org/10.1073/pnas.2305016120. *Use:* justification for LLM-assisted training labels, validated against human labels.

## Attention measures
15. Mestyán, M., Yasseri, T., & Kertész, J. (2013). Early prediction of movie box office success based on Wikipedia activity big data. *PLoS ONE*, 8(8), e71226. https://doi.org/10.1371/journal.pone.0071226. *Use:* Wikipedia page views as a measure of collective attention (H5).

## Data sources and tools (cite in Dataset section)
- YouTube Data API v3. https://developers.google.com/youtube/v3
- Google Fact Check Tools API (ClaimReview). https://developers.google.com/fact-check/tools/api
- Wikimedia REST API, Pageviews. https://wikitech.wikimedia.org/wiki/Analytics/AQS/Pageviews
- Pedregosa, F. et al. (2011). Scikit-learn: Machine learning in Python. *JMLR*, 12, 2825–2830.
