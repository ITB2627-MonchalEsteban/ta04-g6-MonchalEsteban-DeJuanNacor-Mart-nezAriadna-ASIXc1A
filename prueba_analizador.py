import xml.etree.ElementTree as ET
import re
import sys
import unicodedata
from lingua import Language, LanguageDetectorBuilder

# --- CONFIGURACIÓN ---
ARCHIVO_XML = "incidencies.xml"
ETIQUETA_REGISTRO = "incidencia"
ETIQUETA_EQUIPO = "etiqueta_del_equipo_texto_corto_ejemplo_202500127"

IDIOMAS_PERMITIDOS = {Language.SPANISH, Language.CATALAN, Language.ENGLISH}

# ==============================================================================
# 1. LISTAS DE TONTERÍAS, USUARIOS FALSOS, PERSONAJES Y SPAM
# ==============================================================================

RESPUESTAS_EVASIVAS = {
    # Castellano
    "no lo se", "no se", "nose", "ni idea", "no tengo ni idea", "no tengo idea",
    "ni puta idea", "ni zorra idea", "ni pajolera idea", "ns", "nc", "ns nc",
    "ns/nc", "no aplica", "na", "n/a", "ninguno", "ninguna", "nada", "todo",
    "todo bien", "todo mal", "sin comentarios", "lo desconozco", "desconocido",
    "no me acuerdo", "no recuerdo", "no lo recuerdo", "paso", "me da igual",
    "no quiero decirlo", "no importa", "da igual", "lo que sea", "cualquiera",
    "a veces", "siempre", "nunca", "quizas", "tal vez", "puede ser", "depende",
    "no se decirte", "ni idea tio", "y yo que se", "yo que se", "preguntale a otro",
    "no es mi problema", "no es cosa mia", "arreglalo", "arregladlo", "arreglarlo",
    "haz tu trabajo", "para eso os pagan", "espabila", "date prisa", "corre",
    "urgente", "muy urgente", "ayuda", "socorro", "auxilio", "por favor",
    "si", "no", "ok", "okay", "vale", "bien", "mal", "regular", "fatal",
    "hola", "hola buenas", "buenas", "buenos dias", "buenas tardes", "buenas noches",
    "adios", "hasta luego", "gracias", "muchas gracias", "de nada", "saludos",
    "me aburro", "estoy aburrido", "estoy aburrida", "tengo hambre", "tengo sueño",
    "quiero irme", "quiero irme a casa", "es viernes", "es lunes", "vaya dia",
    "anonimo", "secreto", "confidencial", "privado", "top secret",
    "test", "testing", "prueba", "probando", "prueba 1", "prueba 2", "ejemplo",
    "texto", "texto de prueba", "relleno", "blas", "bla", "bla bla", "bla bla bla",
    "etc", "etcetera", "patata", "croqueta", "macarrones", "pizza", "cerveza",
    "birra", "cafe", "siesta", "fiesta", "lol", "lmao", "xd", "uwu", "owo",
    "jajaja", "jaja", "jeje", "jiji", "jojo", "hehe", "haha", "bruh", "bro",
    "gg", "ez", "rip", "f", "wtf", "omg", "idk", "nvm", "tbd", "tba",

    # Catalán
    "no ho se", "no se pas", "no en tinc ni idea", "ni idea", "res", "cap",
    "tot", "tot be", "tot malament", "no aplica", "no me n'enrecordo",
    "no ho recordo", "desconegut", "prova", "provant", "exemple", "tant se val",
    "m'es igual", "el que sigui", "qualsevol", "de vegades", "sempre", "mai",
    "potser", "depen", "no es el meu problema", "arregleu-ho",
    "arregla-ho", "feu la vostra feina", "ajuda", "socors", "si", "no",
    "d'acord", "dacord", "be", "malament", "fatal", "hola", "bon dia",
    "bona tarda", "bona nit", "adeu", "gracies", "moltes gracies", "salutacions",
    "m'avorreixo", "tinc gana", "tinc son", "vull marxar", "vull anar a casa",
    "es divendres", "es dilluns", "anonim", "secret", "patata", "croqueta",

    # Inglés
    "i dont know", "dont know", "no idea", "nothing", "none", "everything",
    "unknown", "not sure", "i am not sure", "im not sure", "whatever", "dunno",
    "no comment", "skip", "pass", "dont care", "i dont care", "not my problem",
    "fix it", "fix this", "do your job", "help", "help me", "asap", "urgent",
    "yes", "no", "maybe", "sometimes", "always", "never", "good", "bad",
    "hello", "hi", "hey", "good morning", "good afternoon", "bye", "thanks",
    "thank you", "bored", "im bored", "hungry", "sleepy", "i want to go home",
    "anonymous", "secret", "sample", "dummy", "blah", "blah blah", "potato"
}

# Nombres genéricos, cuentas de sistema y juegos de palabras clásicos
NOMBRES_FALSOS = {
    "nombre", "tu nombre", "mi nombre", "nombre apellido", "nombre y apellido",
    "nombre apellidos", "apellido", "apellidos", "sin nombre", "no tengo nombre",
    "usuario", "un usuario", "el usuario", "usuario anonimo", "usuario de prueba",
    "usuario generico", "usuario temporal", "usuario invitado", "usuario demo",
    "user", "test user", "user test", "demo user", "guest user", "dummy user",
    "fake user", "sample user", "temp user", "default user", "anonymous user",
    "guest", "invitado", "admin", "administrador", "administrator", "root",
    "sysadmin", "superuser", "webmaster", "operator", "helpdesk",
    "informatico", "el informatico", "becario", "el becario", "jefe", "el jefe",
    "director", "el director", "nadie", "ninguno", "yo", "yo mismo", "tu",
    "el", "ella", "nosotros", "vosotros", "ellos", "alguien", "persona",
    "cliente", "empleado", "trabajador", "operario", "tecnico", "alumno", "estudiante",
    "pepito", "juanito", "jaimito", "fulanito", "menganito", "zutanito",
    "perengano", "cosme fulanito", "perico", "perico de los palotes",
    "fulanito de tal", "armando paredes", "aquiles bailo", "alan brito",
    "susana horia", "elvis tek", "elena nito", "aitor tilla", "dolores fuertes",
    "luz cuesta", "armando bronca", "esteban dido", "enrique cido",
    "john doe", "jane doe", "foo", "bar", "foobar", "baz", "qux", "nom",
    "el meu nom", "sense nom", "ningu", "usuari", "convidat", "el becari",
    "usuari prova", "usuari convidat", "null", "undefined", "nan", "void"
}

# Superhéroes, villanos, personajes de ficción, anime, videojuegos y dibujos animados
PERSONAJES_FICCION = [
    # Superhéroes y cómics (DC / Marvel)
    "batman", "bruce wayne", "superman", "clark kent", "spiderman", "spider man",
    "peter parker", "iron man", "ironman", "tony stark", "hulk", "bruce banner",
    "thor", "loki", "capitan america", "captain america", "steve rogers",
    "deadpool", "wade wilson", "wolverine", "lobezno", "logan", "joker",
    "el joker", "guason", "harley quinn", "thanos", "venom", "aquaman",
    "wonder woman", "mujer maravilla", "linterna verde", "green lantern",
    "doctor strange", "black panther", "pantera negra", "ant man", "antman",
    "daredevil", "punisher", "magneto", "profesor x", "charles xavier",
    "robin", "batgirl", "catwoman", "pinguino", "acertijo", "lex luthor",

    # Anime y Manga
    "goku", "son goku", "vegeta", "gohan", "piccolo", "freezer", "krilin",
    "naruto", "naruto uzumaki", "sasuke", "sasuke uchiha", "kakashi", "itachi",
    "luffy", "monkey d luffy", "zoro", "roronoa zoro", "sanji", "chopper",
    "pikachu", "ash ketchum", "charizard", "mewtwo", "doraemon", "nobita",
    "shin chan", "shinnosuke", "oliver atom", "benji price", "seiya",
    "eren yeager", "levi ackerman", "tanjiro", "nezuko", "saitama", "light yagami",

    # Dibujos animados y animación
    "bob esponja", "spongebob", "patricio estrella", "calamardo", "don cangrejo",
    "homer simpson", "homero simpson", "bart simpson", "lisa simpson",
    "marge simpson", "maggie simpson", "ned flanders", "mr burns",
    "peter griffin", "stewie griffin", "brian griffin", "quagmire",
    "rick sanchez", "morty smith", "bender", "shrek", "fiona", "gato con botas",
    "mickey mouse", "pato donald", "goofy", "pluto", "bugs bunny", "pato lucas",
    "scooby doo", "garfield", "peppa pig", "pocoyo", "phineas", "ferb",
    "perry el ornitorrinco", "finn el humano", "jake el perro", "ben 10",
    "buzz lightyear", "woody", "rayo mcqueen", "wall e", "elsa", "olaf",

    # Cine, Series, Fantasía y Videojuegos
    "harry potter", "hermione granger", "ron weasley", "voldemort", "dumbledore",
    "severus snape", "draco malfoy", "dobby", "darth vader", "anakin skywalker",
    "luke skywalker", "yoda", "maestro yoda", "obi wan", "han solo", "chewbacca",
    "mandalorian", "grogu", "baby yoda", "palpatine", "r2d2", "c3po",
    "gandalf", "frodo", "frodo bolson", "legolas", "aragorn", "gollum", "sauron",
    "mario bros", "super mario", "luigi", "bowser", "wario", "waluigi", "yoshi",
    "sonic", "kratos", "master chief", "jefe maestro", "geralt de rivia",
    "walter white", "heisenberg", "jesse pinkman", "saul goodman", "gus fring",
    "thomas shelby", "michael scott", "dwight schrute", "sheldon cooper",
    "jack sparrow", "terminator", "robocop", "john wick", "rambo",
    "rocky balboa", "chuck norris", "macgyver", "mcgyver", "sherlock holmes",
    "dracula", "frankenstein", "tarzan", "zorro", "el zorro", "chucky",
    "freddy krueger", "jason voorhees", "hannibal lecter", "forrest gump",

    # Clásicos españoles / catalanes
    "mortadelo", "filemon", "superlopez", "zipi y zape", "carpanta",
    "rompetechos", "torrente", "jose luis torrente", "curro jimenez",
    "don quijote", "sancho panza", "el cid", "lazarillo de tormes",
    "son goku", "bola de drac", "en patufet", "massagran"
]

FRASES_TROLL_Y_MEMES = [
    # Excusas absurdas de informática
    "tiene covid", "ha cogido el covid", "esta enfermo", "esta cansado",
    "esta triste", "esta deprimido", "necesita vacaciones", "esta de vacaciones",
    "esta en huelga", "se ha declarado en huelga", "se ha suicidado",
    "ha muerto", "ha fallecido", "descanse en paz", "esta poseido",
    "tiene un fantasma", "hay un duende", "un duende dentro", "le falta cafe",
    "necesita un cafe", "le he tirado cafe", "se ha comido el cable",
    "el gato se comio", "el perro se comio", "el raton se ha escapado",
    "se ha escapado el raton", "no tiene gasolina", "sin gasolina",
    "se quedo sin pilas", "faltan pilas", "condensador de fluzo",
    "junta de la trocola", "la trocola", "bujias", "aceite del motor",
    "dale un golpe", "darle un golpe", "a base de golpes", "martillazo",
    "tiralo por la ventana", "tirarlo por la ventana", "comprad uno nuevo",
    "comprar uno nuevo", "no hay internet en el mundo", "se cayo el mundo",
    "culpa del becario", "fue el becario", "error capa 8", "capa 8",
    "entre la silla y el teclado", "pebkac", "id10t", "pc load letter",
    "apagar y encender", "has probado a apagar", "delete system32",
    "borrar system32", "rm -rf", "alt f4", "alt+f4",

    # Memes y copypastas
    "lorem ipsum", "dolor sit amet", "consectetur adipiscing",
    "eiusmod tempor", "incididunt ut labore", "en un lugar de la mancha",
    "cuyo nombre no quiero acordarme", "erase una vez", "habia una vez",
    "colorin colorado", "padre nuestro que estas", "ave maria purisima",
    "never gonna give you up", "never gonna let you down", "rickroll",
    "according to all known laws", "segun todas las leyes conocidas",
    "skibidi", "gyatt", "rizz", "sigma", "mewing", "fanum tax", "amogus",
    "among us", "bababooey", "deez nuts", "ligma", "sugma", "joe mama",
    "tu vieja", "tu hermana", "tu madre", "tu padre", "el que lo lea",
    "puto el que lo lea", "tonto el que lo lea", "hola mama salgo en",
    "primer comentario", "viva españa", "visca catalunya", "arriba españa",
    "minecraft", "fortnite", "roblox", "valorant", "league of legends",
    "counter strike", "brawl stars", "clash royale", "candy crush",
    "suscribete", "sigueme en", "follow me", "link en la bio"
]

INSULTOS_Y_PALABROTAS = [
    # Castellano
    "gilipollas", "imbecil", "idiota", "subnormal", "retrasado", "retrasada",
    "mongolo", "mongola", "capullo", "cabron", "cabrona", "cabrones",
    "hijoputa", "hijo de puta", "hija de puta", "hijos de puta", "puta", "puto",
    "putos", "putas", "mierda", "una mierda", "vaya mierda", "puta mierda",
    "comemierda", "joder", "coño", "hostia", "ostia", "carajo", "verga",
    "polla", "cipote", "pito", "chocho", "cojones", "huevos", "pelotas",
    "tocapelotas", "toca pelotas", "mamada", "mamon", "mamona", "pringao",
    "pringado", "inutil", "inutiles", "vagos", "payaso", "payasos",
    "maricon", "marica", "zorra", "perra", "bastardo", "malparido",
    "huevon", "pendejo", "boludo", "pelotudo", "culiao", "weon", "conchetumare",
    "vete a la mierda", "que os den", "que te den", "me cago en",

    # Catalán
    "gilipolles", "estupid", "estupida", "capull", "cabro", "cabrons",
    "fill de puta", "fills de puta", "merda", "una merda", "quina merda",
    "puta merda", "collons", "fot-li", "ves a cagar", "ves a la merda",
    "em cago en", "pallasso", "pallassos", "inutils", "ganduls",

    # Inglés
    "fuck", "fucking", "fucker", "motherfucker", "shit", "bullshit", "horseshit",
    "bitch", "bitches", "asshole", "arsehole", "dickhead", "dick", "cock",
    "pussy", "bastard", "cunt", "twat", "wanker", "slut", "whore", "retard",
    "retarded", "moron", "dumbass", "jackass", "stfu", "gtfo", "suck my",
    "eat shit", "go to hell", "screw you", "fuck you", "fuck off"
]

DOMINIOS_BASURA = (
    "youtube.com", "youtu.be", "tiktok.com", "instagram.com", "twitch.tv",
    "facebook.com", "twitter.com", "x.com", "reddit.com", "discord.gg",
    "pornhub.com", "xvideos.com", "xnxx.com", "onlyfans.com", "netflix.com",
    "spotify.com", "yopmail.com", "mailinator.com", "10minutemail.com",
    "tempmail.com", "guerrillamail.com", "test.com", "prueba.com", "fake.com",
    "ejemplo.com", "example.com", "nadie.com", "no.com", "asdf.com", "qwerty.com"
)

# ==============================================================================
# 2. NORMALIZACIÓN Y COMPILACIÓN EN MEMORIA
# ==============================================================================

def normalizar_texto(texto):
    texto = texto.lower().strip()
    texto = ''.join(
        c for c in unicodedata.normalize('NFD', texto)
        if unicodedata.category(c) != 'Mn'
    )
    return re.sub(r'\s+', ' ', texto)

def limpiar_puntuacion(texto_norm):
    limpio = re.sub(r'[^a-z0-9\s]', ' ', texto_norm)
    return re.sub(r'\s+', ' ', limpio).strip()

EVASIVAS_SET = {limpiar_puntuacion(normalizar_texto(r)) for r in RESPUESTAS_EVASIVAS}
NOMBRES_FALSOS_SET = {limpiar_puntuacion(normalizar_texto(n)) for n in NOMBRES_FALSOS}

PATRON_PERSONAJES = re.compile(
    r'\b(?:' + '|'.join(re.escape(normalizar_texto(p)) for p in PERSONAJES_FICCION) + r')\b'
)
PATRON_MEMES = re.compile(
    r'\b(?:' + '|'.join(re.escape(normalizar_texto(f)) for f in FRASES_TROLL_Y_MEMES) + r')\b'
)
PATRON_INSULTOS = re.compile(
    r'\b(?:' + '|'.join(re.escape(normalizar_texto(i)) for i in INSULTOS_Y_PALABROTAS) + r')\b'
)
PATRON_DOMINIOS = re.compile(
    r'(?:' + '|'.join(re.escape(d) for d in DOMINIOS_BASURA) + r')',
    re.IGNORECASE
)

detector = LanguageDetectorBuilder.from_languages(
    Language.SPANISH,
    Language.CATALAN,
    Language.ENGLISH,
    Language.FRENCH,
    Language.GERMAN,
    Language.ITALIAN,
    Language.PORTUGUESE,
    Language.ROMANIAN,
    Language.POLISH
).with_low_accuracy_mode().build()

# --- EXPRESIONES REGULARES COMPILADAS ---
RE_ETIQUETA_VALIDA = re.compile(r'^202\d{6}$')

# Cuentas genéricas tipo TEST_USER, test_user_01, USER123, ADMIN_TEST, GUEST_02, USUARIO_PRUEBA...
RE_USUARIO_GENERICO = re.compile(
    r'^(?:test|user|usuario|usuari|admin|administrador|administrator|root|sysadmin|'
    r'guest|invitado|convidat|demo|prueba|prova|temp|dummy|fake|sample|dev|qa|'
    r'anon|anonimo|anonymous|null|none|undefined|nan|void|default|generico)'
    r'(?:[_\-\s.]*(?:test|user|usuario|usuari|admin|guest|invitado|convidat|'
    r'demo|prueba|prova|temp|dummy|fake|cuenta|account|sys|dev|qa|\d+))*$',
    re.IGNORECASE
)

# Inyecciones SQL / XSS / XXE / Comandos peligrosos
RE_ATAQUE_BD = re.compile(
    r"(?i)("
    r"'\s*(?:or|and)\s*['\d]+=['\d]+"
    r"|\bunion\s+(?:all\s+)?select\b"
    r"|\bselect\b.{1,40}\bfrom\b"
    r"|\b(?:drop|truncate|alter)\s+(?:table|database|schema)\b"
    r"|\binsert\s+into\b.{1,40}\bvalues\b"
    r"|\bdelete\s+from\b"
    r"|\bupdate\b.{1,30}\bset\b"
    r"|\bexec(?:\s|\()+xp_"
    r"|;\s*(?:drop|select|insert|delete|update|shutdown)\b"
    r"|/\*.*?\*/"
    r"|'\s*--"
    r"|<\s*script\b"
    r"|javascript\s*:"
    r"|\bon(?:error|load|click|mouseover)\s*="
    r"|<!(?:doctype|entity)\b"
    r")"
)

# Arte ASCII, Binario y Morse
RE_CAJAS = re.compile(r'[\u2500-\u259F]')
RE_SIMBOLOS_REP = re.compile(r'([_/\\|*#=~-]{4,})')
RE_NO_LETRAS = re.compile(r'[^a-zA-Z0-9áéíóúÁÉÍÓÚñÑüÜçÇ·\s.,;:¿?¡!()"-]')
RE_BINARIO = re.compile(r'(?:\b[01]{8}\b\s*){2,}|\b[01]{16,}\b')
RE_MORSE = re.compile(r'(?:^|\s)(?:[.-]{1,6}(?:\s+|/)){2,}[.-]{1,6}(?:\s|$)')

# Aporreo de teclado y repeticiones absurdas
RE_TECLADO_SMASH = re.compile(
    r'(?:asdf|sdfg|dfgh|fghj|ghjk|hjkl|qwer|wert|erty|rtyu|tyui|yuio|uiop|'
    r'zxcv|xcvb|cvbn|vbnm|qaz|wsx|edc|rfv|tgb|yhn|ujm|poiu|lkjh|mnbv|'
    r'12345|23456|34567|45678|56789|09876|98765|87654|76543|65432)',
    re.IGNORECASE
)
RE_LETRAS_REPETIDAS = re.compile(r'([a-zA-ZáéíóúÁÉÍÓÚñÑ])\1{3,}')
RE_PATRON_ALTERNO = re.compile(r'\b([a-zA-Z]{2,3})\1{2,}\b', re.IGNORECASE)
RE_CONSONANTES_IMPOSIBLES = re.compile(r'[bcdfghjklmnpqrstvwxyz]{6,}', re.IGNORECASE)
RE_CORREO_FALSO = re.compile(r'^[a-z0-9]{1,2}@[a-z0-9]{1,2}\.[a-z]{2,3}$', re.IGNORECASE)
RE_TELEFONO_REPETIDO = re.compile(r'^(\d)\1{6,}$')

# Idiomas y alfabetos ajenos
RE_CARACTERES_AJENOS = re.compile(
    r'[^\x00-\x7F'
    r'áéíóúÁÉÍÓÚàèòÀÈÒïüÏÜñÑçÇ·'
    r'¿¡€°ªº«»“”‘’—–…\s]'
)
RE_SOLO_PALABRAS = re.compile(r'[^a-zA-ZáéíóúÁÉÍÓÚàèòÀÈÒïüÏÜñÑçÇ·\s]')

# ==============================================================================
# 3. FUNCIONES DE DETECCIÓN POR CATEGORÍA
# ==============================================================================

def es_etiqueta_valida(texto):
    if not texto or not texto.strip():
        return True
    return bool(RE_ETIQUETA_VALIDA.match(texto.strip()))

def es_ataque_bd(texto):
    return bool(RE_ATAQUE_BD.search(texto))

def es_ascii_binario_o_morse(texto):
    if not texto or not texto.strip():
        return False
    if texto.count('\n') >= 3:
        return True
    if RE_CAJAS.search(texto) or RE_SIMBOLOS_REP.search(texto):
        return True
    if RE_BINARIO.search(texto) or RE_MORSE.search(texto):
        return True
        
    texto_limpio = texto.strip()
    if len(texto_limpio) > 15:
        simbolos = len(RE_NO_LETRAS.findall(texto_limpio))
        if (simbolos / len(texto_limpio)) > 0.35:
            return True
    return False

def es_insulto_meme_o_spam(texto_campo):
    if PATRON_DOMINIOS.search(texto_campo):
        return True
    norm = normalizar_texto(texto_campo)
    if PATRON_INSULTOS.search(norm):
        return True
    if PATRON_MEMES.search(norm):
        return True
    return False

def es_aporreo_teclado_o_gibberish(texto_campo):
    txt = texto_campo.strip()
    
    if RE_CORREO_FALSO.match(txt) or RE_TELEFONO_REPETIDO.match(txt):
        return True
    if RE_TECLADO_SMASH.search(txt):
        return True
    if RE_LETRAS_REPETIDAS.search(txt) or RE_PATRON_ALTERNO.search(txt):
        return True
    if RE_CONSONANTES_IMPOSIBLES.search(txt):
        return True

    solo_letras = [c for c in txt if c.isalpha()]
    if len(solo_letras) > 25:
        mayusculas = sum(1 for c in solo_letras if c.isupper())
        if (mayusculas / len(solo_letras)) > 0.85:
            return True

    return False

def es_evasiva_o_dato_falso(texto_campo):
    txt = texto_campo.strip()
    
    # 1. Cuentas genéricas tipo TEST_USER, user_01, ADMIN123, guest, null...
    if RE_USUARIO_GENERICO.match(txt):
        return True

    norm = normalizar_texto(txt)
    
    # 2. Superhéroes y personajes ficticios (incluso si ponen Batman123 o Batman_01)
    sin_numeros_ni_guiones = re.sub(r'[\d_.-]+', ' ', norm).strip()
    if PATRON_PERSONAJES.search(sin_numeros_ni_guiones):
        return True

    limpio = limpiar_puntuacion(norm)
    
    # 3. Si solo puso signos de puntuación ("...", "???")
    if not limpio:
        return True
        
    # 4. Evasivas o nombres falsos exactos
    if limpio in EVASIVAS_SET or limpio in NOMBRES_FALSOS_SET:
        return True
        
    # 5. Frases que empiezan directamente con una evasiva
    if limpio.startswith(("no lo se ", "no ho se ", "ni idea ", "i dont know ", "no se ")):
        return True
        
    return False

def es_idioma_invalido(texto_combinado):
    if not texto_combinado.strip():
        return False

    if RE_CARACTERES_AJENOS.search(texto_combinado):
        return True

    solo_palabras = RE_SOLO_PALABRAS.sub('', texto_combinado).strip()
    if len(solo_palabras) < 4:
        return True

    if len(solo_palabras) < 20 or len(solo_palabras.split()) < 4:
        return False

    idioma = detector.detect_language_of(solo_palabras)
    if idioma is not None and idioma not in IDIOMAS_PERMITIDOS:
        return True

    return False

# ==============================================================================
# 4. VISUALIZACIÓN Y PROCESAMIENTO PRINCIPAL
# ==============================================================================

def mostrar_barra(correctos, desglose):
    total_malos = sum(desglose.values())
    total = correctos + total_malos
    
    if total == 0:
        print("No se encontraron registros para analizar.")
        return

    pct_ok = (correctos / total) * 100
    pct_mal = (total_malos / total) * 100

    ancho_barra = 42
    bloques_ok = int(round((correctos / total) * ancho_barra))
    bloques_mal = ancho_barra - bloques_ok

    VERDE = "\033[92m"
    ROJO = "\033[91m"
    AMARILLO = "\033[93m"
    MAGENTA = "\033[95m"
    NEGRITA = "\033[1m"
    RESET = "\033[0m"

    barra = f"{VERDE}{'█' * bloques_ok}{ROJO}{'█' * bloques_mal}{RESET}"

    print("\n" + "=" * 68)
    print(f"{NEGRITA}📊 AUDITORÍA DE INCIDENCIAS DE INFORMÁTICA (Total: {total}){RESET}")
    print("=" * 68)
    print(f"[{barra}]")
    print(f"{VERDE}✔ Válidos para soporte : {correctos:<5} ({pct_ok:.1f}%){RESET}")
    print(f"{ROJO}✘ Descartados (basura) : {total_malos:<5} ({pct_mal:.1f}%){RESET}")
    print(f"{MAGENTA}   ├─ 🚨 Inyección BD / XSS           : {desglose['bd']}{RESET}")
    print(f"{AMARILLO}   ├─ 🏷️  Etiqueta equipo inválida     : {desglose['etiqueta']}{RESET}")
    print(f"{AMARILLO}   ├─ 🤖 ASCII / Binario / Morse       : {desglose['codigo']}{RESET}")
    print(f"{AMARILLO}   ├─ 🤬 Insultos / Memes / Spam       : {desglose['troll']}{RESET}")
    print(f"{AMARILLO}   ├─ ⌨️  Aporreo teclado / Mayús.     : {desglose['teclado']}{RESET}")
    print(f"{AMARILLO}   ├─ 🦸 TEST_USER / Batman / Evasivas : {desglose['evasiva']}{RESET}")
    print(f"{AMARILLO}   └─ 🌍 Otro idioma / Alfabeto raro   : {desglose['idioma']}{RESET}")
    print("=" * 68 + "\n")

def analizar_xml():
    print("Cargando archivo XML...")
    try:
        tree = ET.parse(ARCHIVO_XML)
        root = tree.getroot()
    except FileNotFoundError:
        print(f"❌ Error: No se encuentra '{ARCHIVO_XML}'.")
        sys.exit(1)
    except ET.ParseError as e:
        print(f"❌ Error de sintaxis en el XML: {e}")
        sys.exit(1)

    registros = root.findall(f".//{ETIQUETA_REGISTRO}")
    if not registros:
        registros = list(root)

    total_registros = len(registros)
    correctos = 0
    desglose = {
        "bd": 0,
        "etiqueta": 0,
        "codigo": 0,
        "troll": 0,
        "teclado": 0,
        "evasiva": 0,
        "idioma": 0
    }

    for i, registro in enumerate(registros, start=1):
        if i % 100 == 0 or i == total_registros:
            print(f"\rProcesando: {i}/{total_registros} registros...", end="", flush=True)

        # 1. Comprobación de la etiqueta del equipo
        campo_etiqueta = registro.find(f".//{ETIQUETA_EQUIPO}")
        texto_etiqueta = campo_etiqueta.text if campo_etiqueta is not None else ""
        
        if texto_etiqueta and es_ataque_bd(texto_etiqueta):
            desglose["bd"] += 1
            continue

        if not es_etiqueta_valida(texto_etiqueta):
            desglose["etiqueta"] += 1
            continue

        # 2. Comprobación campo por campo
        motivo = None
        textos_formulario = []

        for campo in registro.iter():
            if campo.tag == ETIQUETA_EQUIPO:
                continue
                
            if campo.text and campo.text.strip():
                txt = campo.text
                if es_ataque_bd(txt):
                    motivo = "bd"
                    break
                if es_ascii_binario_o_morse(txt):
                    motivo = "codigo"
                    break
                if es_insulto_meme_o_spam(txt):
                    motivo = "troll"
                    break
                if es_aporreo_teclado_o_gibberish(txt):
                    motivo = "teclado"
                    break
                if es_evasiva_o_dato_falso(txt):
                    motivo = "evasiva"
                    break
                textos_formulario.append(txt.strip())
        
        if motivo:
            desglose[motivo] += 1
            continue

        # 3. Comprobación global de idioma, alfabetos extraños y contenido mínimo
        texto_completo = " ".join(textos_formulario)
        if es_idioma_invalido(texto_completo):
            desglose["idioma"] += 1
        else:
            correctos += 1

    print()
    mostrar_barra(correctos, desglose)

if __name__ == "__main__":
    analizar_xml()