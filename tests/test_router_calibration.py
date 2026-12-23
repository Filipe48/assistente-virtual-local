from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from assistant_core.cache import TTLCache
from assistant_core.document_library_store import DocumentLibraryStore
from assistant_core.orchestrator import AssistantOrchestrator
from assistant_core.plugin_state import PluginStateStore
from assistant_core.plugins.contracts import PluginRegistry
from assistant_plugins.builtin.document_library import DocumentLibraryPlugin
from assistant_plugins.builtin.web_search import WebSearchPlugin
from tests.helpers import FakePlugin, FakeProvider, make_settings


class RouterCalibrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.settings = make_settings(Path(tempfile.mkdtemp()))
        self.provider = FakeProvider()

        self.doc_store = DocumentLibraryStore(
            self.settings.document_library_db_path,
            files_dir=self.settings.document_library_files_dir,
        )
        self.doc_plugin = DocumentLibraryPlugin(self.doc_store)
        self.web_plugin = WebSearchPlugin()
        self.files_plugin = FakePlugin("workspace_files")
        self.notes_plugin = FakePlugin("notes")
        self.db_plugin = FakePlugin("database")
        self.yt_plugin = FakePlugin("youtube")
        self.music_plugin = FakePlugin("music_media")

        self.state_store = PluginStateStore(
            self.settings.plugin_state_path,
            {
                "document_library": True,
                "web_search": True,
                "workspace_files": True,
                "notes": True,
                "database": True,
                "youtube": True,
                "music_media": True,
            },
        )
        self.registry = PluginRegistry(
            self.settings,
            self.state_store,
            [
                self.doc_plugin,
                self.web_plugin,
                self.files_plugin,
                self.notes_plugin,
                self.db_plugin,
                self.yt_plugin,
                self.music_plugin,
            ],
        )
        self.orchestrator = AssistantOrchestrator(
            self.settings,
            self.provider,
            self.registry,
            TTLCache(),
            TTLCache(),
            TTLCache(),
        )

    # ------------------------------------------------------------------
    # Phase 4 Benchmark Batteries (45 queries)
    # ------------------------------------------------------------------
    async def test_phase4_direct_conversation_queries(self) -> None:
        queries = [
            "Ola, tudo bem com voce?",
            "Explique o que e recursao em programacao.",
            "Me de uma ideia criativa para um jogo de tabuleiro.",
            "Qual a diferenca entre uma lista e uma tupla em Python?",
            "Escreva um poema curto sobre estrelas e o universo.",
            "Como funciona o algoritmo de busca binaria?",
            "Qual e a capital da Franca?",
            "Explique o conceito de polimorfismo em orientacao a objetos.",
            "O que e a teoria da relatividade geral de Einstein?",
            "Me ajude a estruturar uma rotina de estudos produtiva.",
            "Qual e a diferenca entre compilador e interpretador?",
            "Boa noite, voce pode me contar uma curiosidade historica?",
        ]
        for query in queries:
            with self.subTest(query=query):
                decision = await self.orchestrator._decide(query, [])
                self.assertEqual(decision.action, "direct_answer")
                self.assertEqual(decision.needed_plugins, [])

    async def test_phase4_document_library_queries(self) -> None:
        queries = [
            "O que diz o documento sobre a politica de reembolso?",
            "Qual e o prazo informado no documento da Aula 2?",
            "Consulte na biblioteca de documentos as condicoes de cancelamento.",
            "No documento de termos de uso, qual e a responsabilidade do usuario?",
            "Compare as regras de garantia presentes nos documentos PDF.",
            "Resuma o conteudo do documento sobre metaheuristicas.",
            "De acordo com o pdf importado, quais sao os requisitos de sistema?",
            "Qual o valor da taxa rescisoria descrita no documento contratual?",
            "O que o documento de seguranca recomenda sobre senhas?",
            "Faca uma sintese dos pontos principais do arquivo salvo na biblioteca.",
        ]
        for query in queries:
            with self.subTest(query=query):
                decision = await self.orchestrator._decide(query, [])
                self.assertEqual(decision.action, "gather_evidence")
                self.assertEqual(decision.needed_plugins, ["document_library"])

    async def test_phase4_web_search_queries(self) -> None:
        queries = [
            "Qual a cotacao do dolar hoje?",
            "Qual e o preco do Bitcoin agora?",
            "Quais sao as principais noticias de tecnologia de hoje?",
            "Como esta a previsao do tempo e clima em Sao Paulo hoje?",
            "Pesquise na internet os resultados dos jogos de futebol de ontem.",
            "Procure na web a ficha tecnica do smartphone Galaxy S24.",
            "Qual a taxa Selic atualizada hoje no Brasil?",
            "Pesquise online os ultimos lancamentos de placas de video deste mes.",
            "Busque na internet quem ganhou a ultima eleicao presidencial.",
            "Qual e o valor do salario minimo atualizado?",
        ]
        for query in queries:
            with self.subTest(query=query):
                decision = await self.orchestrator._decide(query, [])
                self.assertEqual(decision.action, "gather_evidence")
                self.assertEqual(decision.needed_plugins, ["web_search"])

    async def test_phase4_ambiguous_and_false_friends_queries(self) -> None:
        queries = [
            "Como redigir um bom documento de visao de produto?",
            "O que e um banco de dados orientado a documentos?",
            "Explique como funciona o Document Object Model DOM no navegador.",
            "Quais sao as sete notas musicais basicas?",
            "Qual e o conceito historico de Web 2.0 e Web 3.0?",
            "Hoje em dia, qual e a importancia da inteligencia artificial na sociedade?",
            "Como implementar um algoritmo de busca em largura em grafos?",
            "O que significa a sigla SQL e para que serve?",
        ]
        for query in queries:
            with self.subTest(query=query):
                decision = await self.orchestrator._decide(query, [])
                self.assertEqual(decision.action, "direct_answer")
                self.assertEqual(decision.needed_plugins, [])

    async def test_phase4_multi_source_queries(self) -> None:
        queries = [
            "Compare o prazo do documento com a cotacao do dolar hoje.",
            "Pesquise na internet alternativas ao servico descrito no documento PDF.",
            "Veja as regras no documento e busque noticias recentes na web sobre a empresa.",
            "Consulte o documento de termos e pesquise na web se ha reclamacoes semelhantes.",
            "O que diz o documento contratual e qual o preco de mercado atual na web?",
        ]
        for query in queries:
            with self.subTest(query=query):
                decision = await self.orchestrator._decide(query, [])
                self.assertEqual(decision.action, "gather_evidence")
                self.assertEqual(sorted(decision.needed_plugins), ["document_library", "web_search"])

    # ------------------------------------------------------------------
    # Phase 4.5 Stress Test Generalization Batteries (70 queries)
    # ------------------------------------------------------------------
    async def test_phase45_false_friends_and_tool_concepts(self) -> None:
        queries = [
            "Como calibrar o monitor de video para design grafico?",
            "Qual a escala de notas musicais pentatonica?",
            "O que caracteriza um documento historico primario?",
            "Qual a diferenca conceitual entre banco de dados relacional e grafo?",
            "Explique a sintaxe basica de uma consulta SQL padrao ANSI.",
            "Qual foi o papel da World Wide Web na globalizacao dos anos 90?",
            "Como funciona a edicao nao-linear de video em computadores?",
            "Quais sao as principais tecnicas de pesquisa cientifica academica?",
            "Como um servidor web processa requisicoes HTTP concorrentes?",
            "O que e um banco de dados colunar e quando utiliza-lo?",
            "Qual a diferenca entre documento digital e documento digitalizado perante a lei?",
            "Como funciona a projecao e selecao na algebra relacional do SQL?",
            "Explique como funciona a compressao de video codec H.264.",
            "Quais sao as notas de rodape e quando usa-las em um artigo?",
            "O que e metodologia de pesquisa qualitativa?",
        ]
        for query in queries:
            with self.subTest(query=query):
                decision = await self.orchestrator._decide(query, [])
                self.assertEqual(decision.action, "direct_answer")
                self.assertEqual(decision.needed_plugins, [])

    async def test_phase45_short_and_informal_and_typos(self) -> None:
        # Direct answer queries
        direct_queries = [
            "O que e SQL?",
            "Como funciona RAG?",
            "Explique docker.",
            "o que e sql e como uza",
            "oq significa arquitetura rag na ia",
            "como redijir um doc de requisitos",
            "me explica como funciona a gravidade de forma simples",
            "qual e a desse negocio de machine learning?",
        ]
        for query in direct_queries:
            with self.subTest(query=query):
                decision = await self.orchestrator._decide(query, [])
                self.assertEqual(decision.action, "direct_answer")
                self.assertEqual(decision.needed_plugins, [])

        # Document queries
        doc_queries = [
            "E no documento da politica?",
            "Busque no pdf.",
            "procure no documeto salvo as regras",
            "tem isso explicado no documento da aula?",
            "da uma olhada no pdf anexado pra achar a clausula",
        ]
        for query in doc_queries:
            with self.subTest(query=query):
                decision = await self.orchestrator._decide(query, [])
                self.assertEqual(decision.action, "gather_evidence")
                self.assertEqual(decision.needed_plugins, ["document_library"])

        # Web search queries
        web_queries = [
            "Pesquise isso na web.",
            "E o preco do Bitcoin?",
            "Mostre as noticias atuais.",
            "pesquize o valor do dolar na internet",
            "qual a cotacao da prata hj",
            "noticias d tecnologia atualizadas",
            "ve ai pra mim na internet as ultimas do campeonato",
            "da uma pesquisada online sobre o lancamento do novo iPhone",
            "e agora, quanto ta a cotacao do euro?",
        ]
        for query in web_queries:
            with self.subTest(query=query):
                decision = await self.orchestrator._decide(query, [])
                self.assertEqual(decision.action, "gather_evidence")
                self.assertEqual(decision.needed_plugins, ["web_search"])

    async def test_phase45_temporal_without_hoje_and_discursive_hoje(self) -> None:
        # Real-time queries without literal "hoje"
        real_time_queries = [
            "Qual a cotacao do barril de petroleo Brent agora?",
            "Qual e o preco atual da acao da Petrobras PETR4?",
            "Quais sao as manchetes recentes de economia no pais?",
            "Pesquise os lancamentos mais recentes de processadores da AMD.",
            "Como esta o clima e a temperatura em Curitiba neste momento?",
            "Qual a taxa de inflacao IPCA acumulada atualizada?",
            "Qual e o valor atual do salario minimo nacional?",
        ]
        for query in real_time_queries:
            with self.subTest(query=query):
                decision = await self.orchestrator._decide(query, [])
                self.assertEqual(decision.action, "gather_evidence")
                self.assertEqual(decision.needed_plugins, ["web_search"])

        # Discursive "hoje" (general discourse / no web needed)
        discursive_queries = [
            "Hoje em dia, como as empresas lidam com a seguranca da informacao?",
            "Qual e a importancia da leitura critica nos dias de hoje?",
            "Atualmente, quais sao os principais paradigmas de programacao adotados?",
            "Como a filosofia contemporanea enxerga a etica na sociedade de hoje?",
            "Hoje em dia, qual e o papel da pedagogia construtivista nas escolas?",
            "Nos dias de hoje, como se define o conceito de privacidade digital?",
        ]
        for query in discursive_queries:
            with self.subTest(query=query):
                decision = await self.orchestrator._decide(query, [])
                self.assertEqual(decision.action, "direct_answer")
                self.assertEqual(decision.needed_plugins, [])

    async def test_phase45_explicit_web_and_doc_and_multi_source(self) -> None:
        # Explicit web
        web_queries = [
            "Pesquise na internet as especificacoes do processador Ryzen 9 7950X.",
            "Procure online o resumo da reuniao do COPOM desta semana.",
            "Busque na web as novidades sobre a missao Artemis da NASA.",
            "Veja na internet qual empresa lidera o mercado de nuvem.",
            "Pesquise o preco de passagens aereas para Lisboa em novembro.",
            "Consulte online a tabela da Copa do Brasil deste ano.",
            "Explique a teoria de RAG e pesquise na web as bibliotecas Python mais usadas hoje.",
        ]
        for query in web_queries:
            with self.subTest(query=query):
                decision = await self.orchestrator._decide(query, [])
                self.assertEqual(decision.action, "gather_evidence")
                self.assertEqual(decision.needed_plugins, ["web_search"])

        # Explicit doc
        doc_queries = [
            "O que diz o documento sobre os deveres do contratante?",
            "Procure no PDF as condicoes de elegibilidade para a bolsa.",
            "Segundo o documento de governanca, quem aprova o orcamento?",
            "Veja na biblioteca de documentos qual e o SLA de atendimento.",
            "Qual e a clausula de rescisao descrita no arquivo salvo?",
            "De acordo com o documento institucional, qual e a missao da organizacao?",
            "Resuma o documento anexado focando exclusivamente nos riscos operacionais.",
            "Me ajude a comparar o conceito academico de microsservicos com o que esta no documento.",
        ]
        for query in doc_queries:
            with self.subTest(query=query):
                decision = await self.orchestrator._decide(query, [])
                self.assertEqual(decision.action, "gather_evidence")
                self.assertEqual(decision.needed_plugins, ["document_library"])

        # Multi-source
        multi_queries = [
            "Compare as clausulas do documento contratual com as noticias recentes na web.",
            "O que diz o documento sobre o produto e qual o preco dele pesquisado online?",
            "Consulte o PDF de diretrizes e busque na internet se ha leis novas sobre o tema.",
            "Verifique o documento de politicas e pesquise na web casos semelhantes no mercado.",
            "De acordo com o documento salvo, qual e a taxa, e como ela se compara com a Selic hoje na internet?",
        ]
        for query in multi_queries:
            with self.subTest(query=query):
                decision = await self.orchestrator._decide(query, [])
                self.assertEqual(decision.action, "gather_evidence")
                self.assertEqual(sorted(decision.needed_plugins), ["document_library", "web_search"])


if __name__ == "__main__":
    unittest.main()
