"""Diálogo com o Gemini para montar um roteiro personalizado.

A IA conduz a conversa perguntando ritmo de viagem, acompanhantes e gastronomia e, com essas
respostas, propõe o roteiro dia a dia. Responde no idioma escolhido, mas preserva em português os
nomes de patrimônios e lugares (ex.: "Parque Nacional de Sete Cidades"). Sem chave, com cota
esgotada ou timeout, um roteiro de perguntas fixo no mesmo idioma mantém a conversa andando.
"""

import asyncio
import logging

from google.genai import types

from app.core.circuit_breaker import obter_breaker
from app.core.config import obter_settings
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.gemini_service import _cliente, limpar_formato_texto

logger = logging.getLogger(__name__)

NOMES_IDIOMA_EN = {
    "pt-BR": "Brazilian Portuguese",
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "zh-CN": "Simplified Chinese",
    "hi": "Hindi",
    "ar": "Arabic",
    "ru": "Russian",
}

INSTRUCAO_CHAT = (
    "You are the travel consultant of 'Guia do Turista Brasil', helping a traveler build a "
    "personalized road-trip itinerary in Brazil through a short conversation.\n"
    "Always answer in {idioma}, in plain text without markdown or asterisks.\n"
    "Before proposing the itinerary, make sure you know: the destination, the travel pace "
    "(relaxed, moderate or intense), who is travelling (alone, couple, family with kids, "
    "friends) and food preferences or restrictions. Ask for whatever is missing, at most two "
    "questions per message.\n"
    "Once you know enough, propose a day-by-day itinerary (morning, afternoon, evening) with one "
    "local dish or restaurant suggestion per day and one practical tip.\n"
    "Keep proper names of Brazilian heritage sites, parks, monuments, neighbourhoods, festivals and "
    "typical dishes in their original Portuguese form (for example 'Parque Nacional de Sete "
    "Cidades', 'Pelourinho', 'baião de dois'); you may add a short translation in parentheses.\n"
    "Be concise: at most 180 words per answer. Never invent prices, opening hours or phone "
    "numbers. Politely refuse topics unrelated to travel in Brazil."
)

# Roteiro de perguntas usado quando o Gemini não está disponível.
ROTEIRO_CONTINGENCIA: dict[str, list[str]] = {
    "pt-BR": [
        "Vamos montar seu roteiro! Qual ritmo você prefere: tranquilo, moderado ou intenso?",
        "Ótimo. Quem vai com você: sozinho, casal, família com crianças ou amigos?",
        "E na comida: alguma preferência ou restrição (vegetariana, sem glúten, frutos do mar)?",
        "Anotei tudo. Use o planejador com essas escolhas para gerar o roteiro completo com "
        "mapa, clima e paradas. Nosso assistente de IA está temporariamente indisponível.",
    ],
    "en": [
        "Let's build your itinerary! Which pace do you prefer: relaxed, moderate or intense?",
        "Great. Who is travelling with you: alone, couple, family with kids or friends?",
        "And food: any preference or restriction (vegetarian, gluten-free, seafood)?",
        "Got it. Use the planner with these choices to generate the full itinerary with map, "
        "weather and stops. Our AI assistant is temporarily unavailable.",
    ],
    "es": [
        "¡Armemos tu itinerario! ¿Qué ritmo prefieres: tranquilo, moderado o intenso?",
        "Genial. ¿Con quién viajas: solo, en pareja, en familia con niños o con amigos?",
        "¿Y la comida: alguna preferencia o restricción (vegetariana, sin gluten, mariscos)?",
        "Anotado. Usa el planificador con estas opciones para generar el itinerario completo con "
        "mapa, clima y paradas. Nuestro asistente de IA no está disponible por ahora.",
    ],
    "fr": [
        "Construisons votre itinéraire ! Quel rythme préférez-vous : tranquille, modéré ou intense ?",
        "Parfait. Avec qui voyagez-vous : seul, en couple, en famille avec enfants ou entre amis ?",
        "Et côté cuisine : une préférence ou restriction (végétarien, sans gluten, fruits de mer) ?",
        "C'est noté. Utilisez le planificateur avec ces choix pour générer l'itinéraire complet "
        "avec carte, météo et arrêts. Notre assistant IA est momentanément indisponible.",
    ],
    "zh-CN": [
        "我们来规划您的行程吧！您喜欢哪种节奏：轻松、适中还是紧凑？",
        "好的。您和谁一起旅行：独自、情侣、带孩子的家庭还是朋友？",
        "饮食方面有什么偏好或禁忌吗（素食、无麸质、海鲜）？",
        "已记录。请在规划器中使用这些选项生成包含地图、天气和停靠点的完整行程。AI 助手暂时不可用。",
    ],
    "hi": [
        "आइए आपका यात्रा कार्यक्रम बनाएँ! आपको कौन-सी गति पसंद है: आरामदायक, मध्यम या तेज़?",
        "बहुत अच्छा। आपके साथ कौन यात्रा कर रहा है: अकेले, जोड़ा, बच्चों के साथ परिवार या दोस्त?",
        "भोजन में कोई पसंद या परहेज़ (शाकाहारी, ग्लूटेन-मुक्त, समुद्री भोजन)?",
        "नोट कर लिया। नक्शे, मौसम और पड़ावों के साथ पूरा कार्यक्रम बनाने के लिए इन विकल्पों के साथ "
        "प्लानर का उपयोग करें। हमारा AI सहायक अभी उपलब्ध नहीं है।",
    ],
    "ar": [
        "لنُعدّ برنامج رحلتك! ما الإيقاع الذي تفضله: هادئ أم معتدل أم مكثف؟",
        "رائع. مع من تسافر: بمفردك، أم مع شريك، أم مع عائلة وأطفال، أم مع أصدقاء؟",
        "وبالنسبة للطعام: هل لديك تفضيل أو قيود (نباتي، خالٍ من الغلوتين، مأكولات بحرية)؟",
        "تم التسجيل. استخدم المخطط بهذه الاختيارات لإنشاء البرنامج الكامل مع الخريطة والطقس "
        "ونقاط التوقف. مساعد الذكاء الاصطناعي غير متاح مؤقتًا.",
    ],
    "ru": [
        "Давайте составим ваш маршрут! Какой темп вы предпочитаете: спокойный, умеренный или "
        "насыщенный?",
        "Отлично. С кем вы путешествуете: один, вдвоём, с семьёй и детьми или с друзьями?",
        "А что с едой: есть предпочтения или ограничения (вегетарианство, без глютена, морепродукты)?",
        "Записал. Используйте планировщик с этими параметрами, чтобы получить полный маршрут с "
        "картой, погодой и остановками. ИИ-ассистент временно недоступен.",
    ],
}


def resposta_contingencia(payload: ChatRequest, idioma: str) -> str:
    perguntas = ROTEIRO_CONTINGENCIA.get(idioma, ROTEIRO_CONTINGENCIA["pt-BR"])
    respondidas = sum(m.papel == "usuario" for m in payload.mensagens) - 1
    return perguntas[min(respondidas, len(perguntas) - 1)]


def _montar_conteudo(payload: ChatRequest) -> list[types.Content]:
    conteudo: list[types.Content] = []
    if payload.destino:
        contexto = f"Planned destination: {payload.destino}"
        if payload.dias_estadia:
            contexto += f", {payload.dias_estadia} day(s)"
        conteudo.append(types.Content(role="user", parts=[types.Part(text=contexto + ".")]))
        conteudo.append(types.Content(role="model", parts=[types.Part(text="OK.")]))
    for mensagem in payload.mensagens:
        conteudo.append(
            types.Content(
                role="user" if mensagem.papel == "usuario" else "model",
                parts=[types.Part(text=mensagem.texto)],
            )
        )
    return conteudo


async def responder_chat(payload: ChatRequest, idioma: str) -> ChatResponse:
    """Nunca lança: em qualquer falha devolve a resposta de contingência no mesmo idioma."""
    config = obter_settings()

    def contingencia() -> str:
        return resposta_contingencia(payload, idioma)

    if not config.gemini_api_key:
        return ChatResponse(resposta=contingencia(), idioma=idioma, fallback=True)

    async def chamar() -> str:
        resposta = await asyncio.wait_for(
            _cliente().aio.models.generate_content(
                model=config.gemini_modelo,
                contents=_montar_conteudo(payload),
                config=types.GenerateContentConfig(
                    system_instruction=INSTRUCAO_CHAT.format(
                        idioma=NOMES_IDIOMA_EN.get(idioma, "Brazilian Portuguese")
                    ),
                    temperature=0.7,
                    max_output_tokens=700,
                ),
            ),
            timeout=config.gemini_timeout_segundos,
        )
        if not resposta.text:
            raise ValueError("Gemini devolveu resposta vazia")
        return limpar_formato_texto(resposta.text)

    texto, usou_fallback = await obter_breaker("gemini").chamar(chamar, contingencia)
    if usou_fallback:
        logger.warning("Chat em contingência: %s", obter_breaker("gemini").ultimo_erro)
    return ChatResponse(resposta=texto, idioma=idioma, fallback=usou_fallback)
