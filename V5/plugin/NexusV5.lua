-- NexusV5 — plugin de producción de Nexus V5. Train Simulator Classic, Lua 5.0.2.
--
-- Contrato 5.2 (V5/docs/contrato-plugin.md): lee el tren, lo escribe 10 veces por segundo y aplica las
-- órdenes de Python. No decide nada y no sabe de trenes: qué mandos leer y cuáles puede mover, y hasta
-- dónde, se lo dice la configuración.
--
-- Reglas de Lua 5.0 (luac -p de RailWorks): sin % ni #; string.gfind, table.getn, math.mod.
-- Los números del juego son de 32 bits: los enteros solo son exactos por debajo de 2^24 (J24).
-- Todo con pcall: un fallo no para el juego. Funciones globales con prefijo N5_.

N5_BUILD = "20261220b"
N5_CONTRATO = "5.2"
N5_MAYOR = "5"

N5_F_SALUDO = "plugins/NexusV5_saludo.txt"
N5_F_CICLO = "plugins/NexusV5_ciclo.txt"
N5_F_ERROR = "plugins/NexusV5_error.txt"
N5_F_CONFIG = "plugins/NexusV5_config.txt"
N5_F_ORDEN = "plugins/NexusV5_orden.txt"

N5_ENTERO_MAX = 16777215
N5_MAX_LEER = 60
N5_MAX_ESCRIBIR = 6
N5_MAX_PARADAS = 30
N5_CONFIG_CADA_S = 2
-- Sin la llave más de este tiempo, al recuperarla empieza otra sesión.
N5_SIN_LLAVE_S = 1

-- Lo que vale sin configuración: solo los datos comunes, y ninguna orden.
function N5_configVacia()
	return { gen = 0, cada = 5, carteles = 0, senales = 0, leer = {}, escribir = {}, servicio = nil, paradas = {},
		vigila = 0, reposo = {}, avisa = {} }
end

function N5_estadoNuevo()
	return {
		llamadas = 0, seq = 0, sesion = nil, rv = "", ms = 0, sinLlaveT = nil,
		config = N5_configVacia(), configT = nil, configTexto = nil, rechazo = "", rechazoGen = 0,
		ordenTexto = nil, ordenSeq = -1, ordenT = -1, ordenAntes = "", ordenRech = -1, ordenMotivo = "",
		vigilaEstado = 0,
		errorN = 0,
	}
end

gN5 = N5_estadoNuevo()
-- Fallos del script de la locomotora: no son de la sesión, sino del vehículo.
gN5Script = { n = 0, err = "" }

-- ---------------------------------------------------------------- texto y ficheros

-- os.clock puede no existir en el Lua del juego: entonces los tiempos salen a 0.
function N5_reloj()
	if os and os.clock then return os.clock() end
	return 0
end

-- Sin nada que rompa el formato clave:valor|…
function N5_txt(x)
	local s = tostring(x)
	s = string.gsub(s, "|", "/")
	s = string.gsub(s, "[\r\n]", " ")
	return s
end

-- Un dato del juego: "x" si falló, "nil" si no hay, 1/0 si es booleano. Nunca 0 por no saberlo.
function N5_val(ok, x, fmt)
	if not ok then return "x" end
	if type(x) == "boolean" then
		if x then return "1" end
		return "0"
	end
	local n = tonumber(x)
	if n == nil then return "nil" end
	if n ~= n then return "x" end
	if n > 1000000000 or n < -1000000000 then return string.format("%.4g", n) end
	return string.format(fmt or "%.4f", n)
end

function N5_call(fmt, fn, a1, a2)
	local ok, r = pcall(Call, fn, a1, a2)
	return N5_val(ok, r, fmt)
end

function N5_leerTodo(ruta)
	local f = io.open(ruta, "r")
	if not f then return nil end
	local texto = f:read("*a")
	f:close()
	return texto
end

function N5_escribir(ruta, texto)
	local f = io.open(ruta, "w")
	if not f then return end
	f:write(texto)
	f:close()
end

-- Los pares clave:valor en su orden. El valor es todo lo que va tras el primer «:», sin recortar.
function N5_pares(texto)
	local lista = {}
	for trozo in string.gfind(texto, "[^|\r\n]+") do
		local _, _, k, v = string.find(trozo, "^([^:]+):(.*)$")
		if k then table.insert(lista, { k = k, v = v }) end
	end
	return lista
end

-- ¿Está entero? Lo último tiene que ser fin:1.
function N5_completo(pares)
	local n = table.getn(pares)
	return n > 0 and pares[n].k == "fin" and pares[n].v == "1"
end

function N5_error(donde, err)
	gN5.errorN = gN5.errorN + 1
	N5_escribir(N5_F_ERROR, "contrato:" .. N5_CONTRATO .. "|build:" .. N5_BUILD ..
		"|sesion:" .. N5_txt(gN5.sesion) .. "|seq:" .. string.format("%d", gN5.seq) ..
		"|donde:" .. donde .. "|error:" .. N5_txt(err) .. "|fin:1")
end

-- ---------------------------------------------------------------- saludo y configuración

function N5_saludo()
	N5_escribir(N5_F_SALUDO, "contrato:" .. N5_CONTRATO .. "|build:" .. N5_BUILD ..
		"|sesion:" .. gN5.sesion .. "|rv:" .. gN5.rv ..
		"|config:" .. string.format("%d", gN5.config.gen) .. "|rechazo:" .. N5_txt(gN5.rechazo) ..
		"|rechazo_gen:" .. string.format("%d", gN5.rechazoGen) .. "|fin:1")
end

-- Un entero entre dos límites, o nil.
function N5_entero(texto, minimo, maximo)
	local n = tonumber(texto)
	if n == nil or n ~= n or n < minimo or n > maximo or math.floor(n) ~= n then return nil end
	return n
end

function N5_existe(mando)
	local ok, r = pcall(Call, "ControlExists", mando, 0)
	return ok and (r == 1 or r == true)
end

-- <mínimo>/<máximo>/<mando>
function N5_rango(v)
	local _, _, a, b, mando = string.find(v, "^([^/]*)/([^/]*)/(.+)$")
	local minimo, maximo = tonumber(a), tonumber(b)
	if mando == nil or minimo == nil or maximo == nil then return nil end
	if not (minimo <= maximo and minimo > -1000000 and maximo < 1000000) then return nil end
	return { mando = mando, minimo = minimo, maximo = maximo }
end

-- El vigilante (5.1): cada «reposo:<valor>/<mando>» tiene que poder moverse con `escribir`.
function N5_validarVigila(c, segundos)
	if segundos == nil then return table.getn(c.reposo) == 0 end
	c.vigila = N5_entero(segundos, 3, 30)
	if c.vigila == nil or table.getn(c.reposo) == 0 then return false end
	for i = 1, table.getn(c.reposo) do
		local _, _, v, mando = string.find(c.reposo[i], "^([^/]*)/(.+)$")
		local valor = tonumber(v)
		local vale = false
		for j = 1, table.getn(c.escribir) do
			local r = c.escribir[j]
			if r.mando == mando and valor and valor >= r.minimo and valor <= r.maximo then vale = true end
		end
		if not vale then return false end
		c.reposo[i] = { mando = mando, valor = valor }
	end
	return true
end

-- A quién avisar (5.2): los «avisa:<mando>», que tienen que estar en `escribir`. Sin la función del
-- script, mover ese mando no haría nada: mejor decirlo que creer que se frena.
function N5_validarAvisa(c, mandos)
	for i = 1, table.getn(mandos) do
		local vale = false
		for j = 1, table.getn(c.escribir) do
			if c.escribir[j].mando == mandos[i] then vale = true end
		end
		if not vale then return "rango" end
		if type(OnControlValueChange) ~= "function" then return "sin_aviso:" .. mandos[i] end
		c.avisa[mandos[i]] = true
	end
	return nil
end

-- La configuración entera, o nil y el motivo. No cambia nada.
function N5_validarConfig(pares)
	local uno = {}
	local c = N5_configVacia()
	local avisa = {}
	for i = 1, table.getn(pares) do
		local k, v = pares[i].k, pares[i].v
		if k == "leer" then table.insert(c.leer, v)
		elseif k == "escribir" then table.insert(c.escribir, v)
		elseif k == "parada" then table.insert(c.paradas, v)
		elseif k == "reposo" then table.insert(c.reposo, v)
		elseif k == "avisa" then table.insert(avisa, v)
		else uno[k] = v end
	end
	local _, _, mayor = string.find(uno.contrato or "", "^(%d+)%.")
	if mayor ~= N5_MAYOR then return nil, "version" end
	if uno.sesion ~= gN5.sesion then return nil, "sesion" end
	if not (uno.gen and uno.cada and uno.carteles and uno.senales) then return nil, "incompleta" end
	if table.getn(c.paradas) > 0 and uno.servicio == nil then return nil, "incompleta" end
	c.gen = N5_entero(uno.gen, 1, N5_ENTERO_MAX)
	c.cada = N5_entero(uno.cada, 1, 60)
	c.carteles = N5_entero(uno.carteles, 0, 10)
	c.senales = N5_entero(uno.senales, 0, 10)
	if not (c.gen and c.cada and c.carteles and c.senales) then return nil, "rango" end
	if c.gen <= gN5.config.gen then return nil, "rango" end
	if table.getn(c.leer) > N5_MAX_LEER or table.getn(c.escribir) > N5_MAX_ESCRIBIR
		or table.getn(c.paradas) > N5_MAX_PARADAS then
		return nil, "demasiados"
	end
	for i = 1, table.getn(c.leer) do
		if not N5_existe(c.leer[i]) then return nil, "no_existe:" .. c.leer[i] end
	end
	for i = 1, table.getn(c.escribir) do
		local r = N5_rango(c.escribir[i])
		if r == nil then return nil, "rango" end
		if not N5_existe(r.mando) then return nil, "no_existe:" .. r.mando end
		c.escribir[i] = r
	end
	c.servicio = uno.servicio
	if not N5_validarVigila(c, uno.vigila) then return nil, "rango" end
	local mal = N5_validarAvisa(c, avisa)
	if mal then return nil, mal end
	c.hayAvisa = table.getn(avisa) > 0
	return c, ""
end

-- Cada 2 s de juego. Un fichero que no ha cambiado no se vuelve a mirar.
function N5_leerConfig(simt)
	if gN5.configT and simt >= gN5.configT and simt - gN5.configT < N5_CONFIG_CADA_S then return end
	gN5.configT = simt
	local texto = N5_leerTodo(N5_F_CONFIG)
	if texto == nil or texto == "" or texto == gN5.configTexto then return end
	gN5.configTexto = texto
	local pares = N5_pares(texto)
	local nueva, motivo = nil, "incompleta"
	if N5_completo(pares) then nueva, motivo = N5_validarConfig(pares) end
	gN5.rechazo = motivo
	gN5.rechazoGen = 0
	if nueva then
		gN5.config = nueva
	else
		for i = 1, table.getn(pares) do
			if pares[i].k == "gen" then gN5.rechazoGen = N5_entero(pares[i].v, 0, N5_ENTERO_MAX) or 0 end
		end
	end
	N5_saludo()
end

-- ---------------------------------------------------------------- órdenes

-- Los mandos que hay que mover, en su orden, o nil y el motivo. No mueve nada.
function N5_validarOrden(uno, pedidos, seq, simt)
	if uno.sesion ~= gN5.sesion then return nil, "sesion" end
	if gN5.config.gen == 0 or tonumber(uno.gen) ~= gN5.config.gen then return nil, "gen" end
	if seq <= gN5.ordenSeq then return nil, "vieja" end
	local caduca = tonumber(uno.caduca)
	if caduca == nil or not (simt <= caduca) then return nil, "caducada" end
	if table.getn(pedidos) == 0 then return nil, "mando" end
	local lista = {}
	for i = 1, table.getn(pedidos) do
		local rango = nil
		for j = 1, table.getn(gN5.config.escribir) do
			if gN5.config.escribir[j].mando == pedidos[i].k then rango = gN5.config.escribir[j] end
		end
		if rango == nil then return nil, "mando" end
		local valor = tonumber(pedidos[i].v)
		-- Escrito así, un valor que no es un número (nan) tampoco pasa.
		if valor == nil or not (valor >= rango.minimo and valor <= rango.maximo) then return nil, "rango" end
		table.insert(lista, { mando = rango.mando, valor = valor })
	end
	return lista, ""
end

-- Al mover el jugador una palanca, el juego llama a OnControlValueChange del script de la locomotora;
-- con SetControlValue, no. Donde el freno va por ahí (Class 143), sin avisar se mueve y no frena.
function N5_moverMandos(lista)
	for i = 1, table.getn(lista) do
		local mando, valor = lista[i].mando, lista[i].valor
		local ok = pcall(Call, "SetControlValue", mando, 0, valor)
		if ok and gN5.config.avisa[mando] then ok = pcall(OnControlValueChange, mando, 0, valor) end
		if not ok then return false end
	end
	return true
end

-- Una orden se mira una sola vez: se aplica o se rechaza, y no se repite.
function N5_leerOrden(simt)
	local texto = N5_leerTodo(N5_F_ORDEN)
	if texto == nil or texto == "" or texto == gN5.ordenTexto then return end
	local pares = N5_pares(texto)
	if not N5_completo(pares) then return end
	gN5.ordenTexto = texto
	local uno, pedidos = {}, {}
	for i = 1, table.getn(pares) do
		local k = pares[i].k
		if k == "contrato" or k == "sesion" or k == "gen" or k == "seq" or k == "caduca" or k == "fin" then
			uno[k] = pares[i].v
		else
			table.insert(pedidos, pares[i])
		end
	end
	local seq = N5_entero(uno.seq, 1, N5_ENTERO_MAX)
	if seq == nil then return end
	local lista, motivo = N5_validarOrden(uno, pedidos, seq, simt)
	if lista then
		local antes = ""
		for i = 1, table.getn(lista) do
			if i > 1 then antes = antes .. "/" end
			antes = antes .. N5_call("%.4f", "GetControlValue", lista[i].mando, 0)
		end
		if N5_moverMandos(lista) then
			gN5.ordenSeq, gN5.ordenT, gN5.ordenAntes = seq, simt, antes
			gN5.vigilaEstado = 1
			return
		end
		motivo = "fallo"
	end
	gN5.ordenRech, gN5.ordenMotivo = seq, motivo
end

-- El vigilante (5.1): si la configuración lo pide y pasan `vigila` segundos sin otra orden, pone los
-- mandos en reposo, una sola vez. Es para quien da tracción: si Python se cae, nadie la quitaría.
-- Estado: 0 sin órdenes todavía, 1 vigilando, 2 ha tenido que actuar.
function N5_vigilar(simt, ya)
	if gN5.config.vigila == 0 or gN5.vigilaEstado ~= 1 then return end
	if not ya and simt >= gN5.ordenT and simt - gN5.ordenT <= gN5.config.vigila then return end
	gN5.vigilaEstado = 2
	N5_moverMandos(gN5.config.reposo)
end

-- ---------------------------------------------------------------- ciclo

function N5_comunes()
	local okp, nx, ny, nz = pcall(Call, "getNearPosition")
	local okh, hora = pcall(SysCall, "ScenarioManager:GetTimeOfDay")
	local oke, esc = pcall(SysCall, "ScenarioManager:GetScenarioTime")
	local okl, via, senal = pcall(Call, "GetCurrentSpeedLimit", 1)
	return "|v:" .. N5_call("%.4f", "GetSpeed") ..
		"|acel:" .. N5_call("%.4f", "GetAcceleration") ..
		"|nx:" .. N5_val(okp, nx, "%.3f") .. "|ny:" .. N5_val(okp, ny, "%.3f") .. "|nz:" .. N5_val(okp, nz, "%.3f") ..
		"|grad:" .. N5_call("%.4f", "GetGradient") ..
		"|masa:" .. N5_call("%.1f", "GetConsistTotalMass") ..
		"|long:" .. N5_call("%.1f", "GetConsistLength") ..
		"|hora:" .. N5_val(okh, hora, "%.2f") .. "|esc_t:" .. N5_val(oke, esc, "%.2f") ..
		"|lim_via:" .. N5_val(okl, via) .. "|lim_senal:" .. N5_val(okl, senal)
end

function N5_carteles()
	local s = ""
	local desde = 0.01
	for i = 1, gN5.config.carteles do
		local ok, t, v, d = pcall(Call, "GetNextSpeedLimit", 0, desde)
		if not ok then return s .. "|l" .. i .. "_t:x" end
		if t == nil or tonumber(t) == -1 then return s end
		s = s .. "|l" .. i .. "_t:" .. N5_val(true, t, "%d") .. "|l" .. i .. "_v:" .. N5_val(true, v) ..
			"|l" .. i .. "_d:" .. N5_val(true, d, "%.1f")
		if tonumber(d) == nil then return s end
		desde = tonumber(d) + 0.1
	end
	return s
end

function N5_senales()
	local s = ""
	local desde = 0
	for i = 1, gN5.config.senales do
		local ok, r, e, d, p = pcall(Call, "GetNextRestrictiveSignal", 0, desde, 10000)
		if not ok then return s .. "|s" .. i .. "_r:x" end
		-- Sin más señales por delante.
		if tonumber(r) == nil or tonumber(r) <= 0 then return s end
		s = s .. "|s" .. i .. "_r:" .. N5_val(true, r, "%d") .. "|s" .. i .. "_e:" .. N5_val(true, e, "%d") ..
			"|s" .. i .. "_p:" .. N5_val(true, p, "%d") .. "|s" .. i .. "_d:" .. N5_val(true, d, "%.1f")
		if tonumber(d) == nil then return s end
		desde = tonumber(d) + 1
	end
	return s
end

-- En la zona de qué paradas está el tren (IsAtDestination, J29): «3», «3/7» o vacío.
function N5_enParadas()
	local c = gN5.config
	if c.servicio == nil then return "" end
	local s = ""
	for i = 1, table.getn(c.paradas) do
		local ok, r = pcall(SysCall, "ScenarioManager:IsAtDestination", c.servicio, c.paradas[i])
		if not ok then return "x" end
		if r == 1 or r == true then
			if s ~= "" then s = s .. "/" end
			s = s .. i
		end
	end
	return s
end

function N5_vigilaTexto()
	local s = ""
	if gN5.config.hayAvisa then s = "|avisa:1" end
	if gN5.config.vigila == 0 then return s end
	return s .. "|vigila:" .. string.format("%d", gN5.vigilaEstado)
end

function N5_conConfig()
	local c = gN5.config
	local s = N5_carteles() .. N5_senales() .. "|en_paradas:" .. N5_enParadas()
	for i = 1, table.getn(c.leer) do
		s = s .. "|c_" .. c.leer[i] .. ":" .. N5_call("%.4f", "GetControlValue", c.leer[i], 0)
	end
	return s .. "|orden_seq:" .. string.format("%d", gN5.ordenSeq) ..
		"|orden_t:" .. string.format("%.3f", gN5.ordenT) .. "|orden_antes:" .. gN5.ordenAntes ..
		"|orden_rech:" .. string.format("%d", gN5.ordenRech) .. "|orden_motivo:" .. gN5.ordenMotivo ..
		N5_vigilaTexto()
end

-- El juego ejecuta una copia del plugin por vehículo (J23): solo trabaja la que tiene la llave. Si
-- la recupera después de un rato (cambio de cabina y vuelta), empieza otra sesión: lo que Python
-- sabía y lo configurado eran de antes.
function N5_llave(simt)
	local ok, llave = pcall(Call, "GetIsEngineWithKey")
	if not ok or not (llave == 1 or llave == true) then
		if gN5.sinLlaveT == nil then gN5.sinLlaveT = simt end
		return false
	end
	-- Solo cuenta el tiempo visto sin llave: un tirón del juego no es un cambio de cabina.
	if gN5.sesion and gN5.sinLlaveT and (simt < gN5.sinLlaveT or simt - gN5.sinLlaveT > N5_SIN_LLAVE_S) then
		N5_vigilar(simt, true)
		gN5 = N5_estadoNuevo()
	end
	gN5.sinLlaveT = nil
	return true
end

function N5_empezarSesion()
	local ok, rv = pcall(Call, "GetRVNumber")
	gN5.rv = ok and rv ~= nil and N5_txt(rv) or ""
	gN5.sesion = string.format("%.0f", os.time()) .. "-" ..
		string.format("%d", math.floor(math.mod(N5_reloj() * 1000, 100000))) .. "-" .. gN5.rv
	os.remove(N5_F_ERROR)
	N5_saludo()
end

function N5_ciclo()
	local t0 = N5_reloj()
	local simt = tonumber(Call("GetSimulationTime", 0))
	if simt == nil then return end
	if not N5_llave(simt) then
		N5_vigilar(simt)
		return
	end
	if gN5.sesion == nil then N5_empezarSesion() end
	gN5.seq = gN5.seq + 1
	N5_leerConfig(simt)
	N5_leerOrden(simt)
	N5_vigilar(simt)
	local d = "contrato:" .. N5_CONTRATO .. "|build:" .. N5_BUILD .. "|sesion:" .. gN5.sesion ..
		"|gen:" .. string.format("%d", gN5.config.gen) .. "|seq:" .. string.format("%d", gN5.seq) ..
		"|rv:" .. gN5.rv .. N5_comunes()
	if gN5.config.gen > 0 then d = d .. N5_conConfig() end
	d = d .. "|ms:" .. string.format("%.2f", gN5.ms)
	if gN5Script.n > 0 then
		d = d .. "|script_n:" .. string.format("%d", gN5Script.n) .. "|script_err:" .. gN5Script.err
	end
	N5_escribir(N5_F_CICLO, d .. "|error_n:" .. string.format("%d", gN5.errorN) ..
		"|simt:" .. string.format("%.3f", simt))
	gN5.ms = (N5_reloj() - t0) * 1000
end

-- ---------------------------------------------------------------- arranque

-- El envoltorio de la app llama al script de la locomotora y después a getdata(): si el primero
-- falla, el plugin no corre (P42DC, J37). Guarda el original en estas globales ANTES de cargar este
-- fichero, así que aquí se protegen. El fallo sale en el ciclo.
function N5_proteger(original)
	if type(original) ~= "function" then return original end
	return function(intervalo)
		local ok, err = pcall(original, intervalo)
		if not ok then
			gN5Script.n = gN5Script.n + 1
			gN5Script.err = N5_txt(err)
		end
	end
end

previous_update = N5_proteger(previous_update)
previous_MainUpdate = N5_proteger(previous_MainUpdate)
previous_Run = N5_proteger(previous_Run)

-- La app llama a esta función global en cada fotograma del vehículo; nunca a Update.
function getdata()
	gN5.llamadas = gN5.llamadas + 1
	if gN5.llamadas < gN5.config.cada then return end
	gN5.llamadas = 0
	local ok, err = pcall(N5_ciclo)
	if not ok then N5_error("ciclo", err) end
end
