-- NexusLab — plugin de laboratorio de Nexus V5 (Fase L). Train Simulator Classic, Lua 5.0.2.
--
-- Mide lo que no sabemos (V5/plan/investigaciones R-01, R-02, R-03, R-04, R-06, R-07):
--   * escribe un ciclo cada `cada` llamadas a getdata() en plugins/NexusLab_ciclo.txt (una línea
--     clave:valor separada por |, como GetData.txt de V4);
--   * lee plugins/NexusLab_config.txt (frecuencia, modo de escritura, cuántos carteles y señales);
--   * aplica plugins/NexusLab_orden.txt solo si es de esta sesión, no ha caducado y es nueva, y
--     devuelve el eco en el ciclo. Nunca hace falta borrarla: una orden vieja no hace nada.
--
-- Reglas de Lua 5.0 (luac -p de RailWorks): sin % ni #; string.gfind, table.getn, math.mod.
-- Todo con pcall: un fallo se escribe en plugins/NexusLab_error.txt y no para el juego.
-- Funciones globales con prefijo Lab_ (por si el juego carga varios plugins en el mismo estado).

LAB_BUILD = "20261212g"
LAB_CONTRATO = "lab-1"

LAB_F_CICLO = "plugins/NexusLab_ciclo.txt"
LAB_F_TMP = "plugins/NexusLab_ciclo.tmp"
LAB_F_CONFIG = "plugins/NexusLab_config.txt"
LAB_F_ORDEN = "plugins/NexusLab_orden.txt"
LAB_F_ERROR = "plugins/NexusLab_error.txt"
LAB_F_SALUDO = "plugins/NexusLab_saludo.txt"
-- Diagnóstico de la llave (lo borra la captura al empezar). Ver Lab_diag.
LAB_F_DIAG = "plugins/NexusLab_diag.txt"
LAB_DIAG_MAX = 12
LAB_DIAG_CADA_S = 5
-- Opcionales, los escribe Python: nombres de mandos (uno por línea, de la RailDriver64.dll) y el
-- servicio con sus paradas (servicio:<nombre> y parada:<nombre>, de Scenario.bin).
LAB_F_MANDOS = "plugins/NexusLab_mandos.txt"
LAB_F_PARADAS = "plugins/NexusLab_paradas.txt"
LAB_MAX_PARADAS = 30

-- Mandos que se buscan en cada tren (los de V4 y algunos más). Los que existen salen en el
-- saludo con su mínimo y máximo, y su valor en cada ciclo (prefijo c_).
LAB_MANDOS = {
	"ThrottleAndBrake", "Regulator", "Throttle", "SimpleThrottle", "VirtualThrottle",
	"TrainBrakeControl", "VirtualBrake", "EngineBrakeControl", "DynamicBrake", "VirtualDynamicBrake",
	"EmergencyBrake", "VirtualEmergencyBrake", "Reverser", "UserVirtualReverser",
	"TrainBrakeCylinderPressureBAR", "TrainBrakeCylinderPressurePSI", "BrakeCylinderPressureBAR",
	"BrakeCylinderPressurePSI", "BrakePipePressureBAR", "BrakePipePressurePSI",
	"AirBrakePipePressurePSI", "MainReservoirPressureBAR", "MainReservoirPressurePSI",
	"MainResPressurePSI", "EqualisingReservoirPressureBAR", "EqReservoirPressurePSI",
	"EqualisingReservoirPressurePSI", "Ammeter", "TractiveEffort", "Effort",
	"SpeedometerMPH", "SpeedometerKPH", "AWS", "AWSWarnCount", "AWSReset", "AWSResetButton",
	"DVDAlarm", "VigilAlarm", "DSD", "DRA", "Sander", "DoorsOpenCloseLeft", "DoorsOpenCloseRight",
	"DoorInterlock", "Startup", "PantographControl", "Headlights", "Horn", "Wipers",
	"ActiveCab", "CabEnd", "CabEndWithKey", "DriverCab", "LeadingCab",
}

gLab = {
	frames = 0, seq = 0, sesion = nil,
	cada = 5, escritura = "directo", carteles = 5, senales = 4, mandos = 1,
	ultimaConfig = -1000, ultimaSimt = 0, ms = 0, renameOk = -1,
	ordenSeq = -1, ordenT = -1, ordenN = 0, ordenRechazo = "", rechazoSeq = -1,
	existentes = nil, rvSaludo = nil, inicio = 1, tuvoLlave = 0,
	diagN = 0, diagT = -1000, scriptN = 0, scriptErr = "",
	mandosTxt = "", listaMandos = nil, servicio = nil, paradas = {},
}

-- os.clock puede no existir en el Lua del juego: entonces los tiempos salen a 0.
function Lab_reloj()
	if os and os.clock then return os.clock() end
	return 0
end

function Lab_num(x, fmt)
	local n = tonumber(x)
	if n == nil then return "nil" end
	if n ~= n then return "nan" end
	return string.format(fmt or "%.4f", n)
end

-- Como Lab_num, pero los booleanos salen 1/0 (varias funciones del juego devuelven true/false).
function Lab_val(x, fmt)
	if type(x) == "boolean" then
		if x then return "1" end
		return "0"
	end
	return Lab_num(x, fmt)
end

-- Llama a una función del juego con pcall: "x" si falla (no existe aquí), si no su valor.
function Lab_probar(fn, a1, a2)
	local ok, r = pcall(Call, fn, a1, a2)
	if not ok then return "x" end
	return Lab_val(r)
end

function Lab_probarSys(fn, a1, a2)
	local ok, r = pcall(SysCall, fn, a1, a2)
	if not ok then return "x" end
	return Lab_val(r)
end

function Lab_leerTodo(ruta)
	local f = io.open(ruta, "r")
	if not f then return nil end
	local texto = f:read("*a")
	f:close()
	return texto
end

function Lab_txt(x)
	if x == nil then return "nil" end
	local s = tostring(x)
	s = string.gsub(s, "|", "/")
	s = string.gsub(s, "\n", " ")
	return s
end

function Lab_error(donde, err)
	local f = io.open(LAB_F_ERROR, "w")
	if f then
		f:write("build:" .. LAB_BUILD .. "|seq:" .. gLab.seq .. "|donde:" .. donde .. "|error:" .. Lab_txt(err))
		f:close()
	end
end

-- Lee clave:valor por línea. Devuelve una tabla (o nil si no existe el fichero).
function Lab_leerPares(ruta)
	local f = io.open(ruta, "r")
	if not f then return nil end
	local texto = f:read("*a")
	f:close()
	local t = {}
	for parte in string.gfind(texto or "", "[^|\n\r]+") do
		local _, _, k, v = string.find(parte, "^([^:]+):(.*)$")
		if k then t[k] = v end
	end
	return t
end

function Lab_leerConfig(simt)
	if simt - gLab.ultimaConfig < 2 and simt >= gLab.ultimaConfig then return end
	gLab.ultimaConfig = simt
	Lab_leerExtras()
	local c = Lab_leerPares(LAB_F_CONFIG)
	if not c then return end
	local n = tonumber(c.cada)
	if n and n >= 1 and n <= 60 then gLab.cada = math.floor(n) end
	if c.escritura == "directo" or c.escritura == "rename" then gLab.escritura = c.escritura end
	n = tonumber(c.carteles)
	if n and n >= 0 and n <= 10 then gLab.carteles = math.floor(n) end
	n = tonumber(c.senales)
	if n and n >= 0 and n <= 10 then gLab.senales = math.floor(n) end
	n = tonumber(c.mandos)
	if n then gLab.mandos = n end
end

-- Mandos de la DLL y paradas del escenario (si Python los ha dejado). Un cambio de la lista de
-- mandos repite el saludo.
function Lab_leerExtras()
	local texto = Lab_leerTodo(LAB_F_MANDOS) or ""
	if texto ~= gLab.mandosTxt then
		gLab.mandosTxt = texto
		local lista = {}
		for linea in string.gfind(texto, "[^\n\r]+") do table.insert(lista, linea) end
		if table.getn(lista) > 0 then gLab.listaMandos = lista else gLab.listaMandos = nil end
		gLab.existentes = nil
	end
	local p = Lab_leerTodo(LAB_F_PARADAS)
	gLab.servicio = nil
	gLab.paradas = {}
	if p then
		for linea in string.gfind(p, "[^\n\r]+") do
			local _, _, k, v = string.find(linea, "^([^:]+):(.*)$")
			if k == "servicio" then gLab.servicio = v end
			if k == "parada" and table.getn(gLab.paradas) < LAB_MAX_PARADAS then table.insert(gLab.paradas, v) end
		end
	end
end

-- Funciones de la API que V4 no usaba (lista de railworks-tstl-template, R-02). En el saludo
-- (una vez) las que no cambian; en cada ciclo, Lab_extrasCiclo.
function Lab_extrasSaludo()
	return "|f_IsExpertMode:" .. Lab_probar("IsExpertMode") ..
		"|f_GetIsPlayer:" .. Lab_probar("GetIsPlayer") ..
		"|f_GetTotalMass:" .. Lab_probar("GetTotalMass") ..
		"|f_GetIsDeadEngine:" .. Lab_probar("GetIsDeadEngine") ..
		"|f_GetSeason:" .. Lab_probarSys("ScenarioManager:GetSeason") ..
		"|f_PrecipTipo:" .. Lab_probarSys("WeatherController:GetCurrentPrecipitationType") ..
		"|f_PrecipDensidad:" .. Lab_probarSys("WeatherController:GetPrecipitationDensity") ..
		"|f_servicio:" .. Lab_txt(gLab.servicio) .. "|f_paradas:" .. table.getn(gLab.paradas)
end

function Lab_extrasCiclo()
	local s = "|te:" .. Lab_probar("GetTractiveEffort") ..
		"|tunel:" .. Lab_probar("GetIsInTunnel") ..
		"|cerca_cam:" .. Lab_probar("GetIsNearCamera") ..
		"|curv200:" .. Lab_probar("GetCurvatureAhead", 200) ..
		"|curv_atras:" .. Lab_probar("GetCurvatureAhead", -50) ..
		"|esc_t:" .. Lab_probarSys("ScenarioManager:GetScenarioTime")
	-- ¿Está el tren en cada parada? (IsAtDestination: la zona que el juego acepta, R-01)
	if gLab.servicio then
		for i = 1, table.getn(gLab.paradas) do
			s = s .. "|dest" .. i .. ":" .. Lab_probarSys("ScenarioManager:IsAtDestination", gLab.servicio, gLab.paradas[i])
		end
	end
	return s
end

function Lab_existe(nombre)
	local ok, r = pcall(Call, "ControlExists", nombre, 0)
	return ok and r == 1
end

-- Una vez por tren (o si cambia el RV): qué mandos existen, con mínimo y máximo, al saludo.
function Lab_saludo(rv)
	gLab.existentes = {}
	local linea = "lab:NexusLab|contrato:" .. LAB_CONTRATO .. "|build:" .. LAB_BUILD ..
		"|sesion:" .. gLab.sesion .. "|rv:" .. Lab_txt(rv)
	local candidatos = gLab.listaMandos or LAB_MANDOS
	linea = linea .. "|fuente_mandos:" .. (gLab.listaMandos and "dll" or "lista")
	for i = 1, table.getn(candidatos) do
		local nombre = candidatos[i]
		if Lab_existe(nombre) then
			table.insert(gLab.existentes, nombre)
			local ok1, mn = pcall(Call, "GetControlMinimum", nombre, 0)
			local ok2, mx = pcall(Call, "GetControlMaximum", nombre, 0)
			if not ok1 then mn = nil end
			if not ok2 then mx = nil end
			linea = linea .. "|m_" .. nombre .. ":" .. Lab_num(mn) .. "/" .. Lab_num(mx)
		end
	end
	linea = linea .. Lab_extrasSaludo()
	local f = io.open(LAB_F_SALUDO, "w")
	if f then f:write(linea) f:close() end
	gLab.rvSaludo = rv
end

-- Una orden rechazada se dice con su número, para no confundirla con otra (R-02).
function Lab_rechazar(seq, motivo)
	gLab.ordenRechazo = motivo
	gLab.rechazoSeq = seq
end

function Lab_aplicarOrden(simt)
	local o = Lab_leerPares(LAB_F_ORDEN)
	if not o then return end
	local seq = tonumber(o.seq)
	if seq == nil or seq == gLab.ordenSeq then return end
	if o.sesion ~= gLab.sesion then Lab_rechazar(seq, "sesion") return end
	local caduca = tonumber(o.caduca)
	if caduca == nil or simt > caduca then Lab_rechazar(seq, "caducada") return end
	if seq < gLab.ordenSeq then Lab_rechazar(seq, "vieja") return end
	local n = 0
	for k, v in pairs(o) do
		if k ~= "seq" and k ~= "sesion" and k ~= "caduca" then
			local valor = tonumber(v)
			if valor ~= nil and Lab_existe(k) then
				Call("SetControlValue", k, 0, valor)
				n = n + 1
			end
		end
	end
	gLab.ordenSeq = seq
	gLab.ordenT = simt
	gLab.ordenN = n
	gLab.ordenRechazo = ""
end

function Lab_carteles()
	local s = ""
	local okc, via, senal = pcall(Call, "GetCurrentSpeedLimit", 1)
	if okc then s = s .. "|lim_via:" .. Lab_num(via) .. "|lim_senal:" .. Lab_num(senal) end
	local desde = 0.01
	for i = 1, gLab.carteles do
		local ok, t, v, d = pcall(Call, "GetNextSpeedLimit", 0, desde)
		if not ok or t == nil or tonumber(t) == -1 then break end
		s = s .. "|l" .. i .. "_t:" .. Lab_num(t, "%d") .. "|l" .. i .. "_v:" .. Lab_num(v) ..
			"|l" .. i .. "_d:" .. Lab_num(d, "%.1f")
		local dn = tonumber(d)
		if dn == nil then break end
		desde = dn + 0.1
	end
	-- El cartel de detrás (para la cola del tren, R-06).
	local okb, tb, vb, db = pcall(Call, "GetNextSpeedLimit", 1, 0.01)
	if okb and tb ~= nil then
		s = s .. "|latras_t:" .. Lab_num(tb, "%d") .. "|latras_v:" .. Lab_num(vb) .. "|latras_d:" .. Lab_num(db, "%.1f")
	end
	return s
end

function Lab_senales()
	local s = ""
	local desde = 0
	for i = 1, gLab.senales do
		local ok, r, e, d, p = pcall(Call, "GetNextRestrictiveSignal", 0, desde, 10000)
		if not ok then s = s .. "|s" .. i .. "_error:1" break end
		s = s .. "|s" .. i .. "_r:" .. Lab_num(r, "%d") .. "|s" .. i .. "_e:" .. Lab_num(e, "%d") ..
			"|s" .. i .. "_d:" .. Lab_num(d, "%.1f") .. "|s" .. i .. "_p:" .. Lab_num(p, "%d")
		local dn = tonumber(d)
		if r == nil or tonumber(r) == nil or tonumber(r) <= 0 or dn == nil then break end
		desde = dn + 1
	end
	return s
end

-- ¿Sigue este vehículo llevando el tren aunque el juego ya no le dé la llave? Con la P42DC
-- (2026-12-12) el plugin se calló a los 0,5 s y lo más probable es que fuera por eso. Sigue si ya
-- tuvo la llave, es del jugador y ningún otro vehículo ha escrito un ciclo con ella.
function Lab_sigueSinLlave()
	if gLab.tuvoLlave ~= 1 then return false end
	local ok, jugador = pcall(Call, "GetIsPlayer")
	if not ok or jugador ~= 1 then return false end
	local c = Lab_leerPares(LAB_F_CICLO)
	if c and c.sesion and c.sesion ~= gLab.sesion and c.llave == "1" then
		gLab.tuvoLlave = 0
		return false
	end
	return true
end

-- Un vehículo sin llave no escribe ciclos: aquí deja dicho por qué (P42DC, 2026-12-12). Añade una
-- línea al fichero: una sola si no es del jugador, y hasta LAB_DIAG_MAX, cada 5 s, si lo es.
function Lab_diag(okk, llave)
	if gLab.diagN >= LAB_DIAG_MAX then return end
	local simt = tonumber(Call("GetSimulationTime", 0)) or 0
	if simt - gLab.diagT < LAB_DIAG_CADA_S and simt >= gLab.diagT then return end
	gLab.diagT = simt
	local jugador = Lab_probar("GetIsPlayer")
	if jugador ~= "1" and jugador ~= "1.0000" then gLab.diagN = LAB_DIAG_MAX end
	gLab.diagN = gLab.diagN + 1
	local f = io.open(LAB_F_DIAG, "a")
	if not f then return end
	f:write("build:" .. LAB_BUILD .. "|vehiculo:" .. string.gsub(tostring(gLab), "table: ", "") ..
		"|rv:" .. Lab_txt(Call("GetRVNumber")) .. "|simt:" .. string.format("%.3f", simt) ..
		"|llave_ok:" .. (okk and "1" or "0") .. "|llave_tipo:" .. type(llave) .. "|llave:" .. Lab_txt(llave) ..
		"|tuvo_llave:" .. gLab.tuvoLlave .. "|jugador:" .. jugador ..
		"|cerca_cam:" .. Lab_probar("GetIsNearCamera") .. "|muerta:" .. Lab_probar("GetIsDeadEngine") ..
		"|v:" .. Lab_probar("GetSpeed") .. "\n")
	f:close()
end

function Lab_ciclo()
	-- El juego ejecuta el plugin en un estado de Lua por vehículo del escenario (41 en «Morning
	-- Rush Hour», 2026-12-12), todos con el mismo fichero. Solo escribe el que lleva la llave (el
	-- tren del jugador); los demás no hacen nada, como el Lua de V4.
	local okk, llave = pcall(Call, "GetIsEngineWithKey")
	local conLlave = okk and llave == 1
	if conLlave then
		gLab.tuvoLlave = 1
	else
		Lab_diag(okk, llave)
		if not Lab_sigueSinLlave() then return end
	end
	local t0 = Lab_reloj()
	local simt = tonumber(Call("GetSimulationTime", 0)) or 0
	if gLab.sesion == nil then
		gLab.sesion = tostring(os.time()) .. "-" .. string.format("%d", math.floor(math.mod(t0 * 1000, 100000)))
	end
	gLab.seq = gLab.seq + 1
	Lab_leerConfig(simt)

	local d = "lab:NexusLab|contrato:" .. LAB_CONTRATO .. "|build:" .. LAB_BUILD ..
		"|sesion:" .. gLab.sesion .. "|seq:" .. gLab.seq ..
		"|cada:" .. gLab.cada .. "|frames:" .. gLab.frames ..
		"|ms_prev:" .. Lab_num(gLab.ms, "%.2f") .. "|escritura:" .. gLab.escritura ..
		"|rename_ok:" .. gLab.renameOk

	d = d .. "|llave:" .. (conLlave and "1" or "0")
	do
		local rv = Call("GetRVNumber")
		if gLab.existentes == nil or rv ~= gLab.rvSaludo then Lab_saludo(rv) end
		if conLlave then Lab_aplicarOrden(simt) end

		local nx, ny, nz = Call("getNearPosition")
		local okf, f1, f2, f3, f4, f5, f6 = pcall(Call, "getFarPosition")
		local okh, hora = pcall(SysCall, "ScenarioManager:GetTimeOfDay")
		d = d .. "|rv:" .. Lab_txt(rv) ..
			"|v:" .. Lab_num(Call("GetSpeed")) ..
			"|acel:" .. Lab_num(Call("GetAcceleration")) ..
			"|grad:" .. Lab_num(Call("GetGradient")) ..
			"|curv:" .. Lab_num(Call("GetCurvature"), "%.6f") ..
			"|masa:" .. Lab_num(Call("GetConsistTotalMass"), "%.1f") ..
			"|long:" .. Lab_num(Call("GetConsistLength"), "%.1f") ..
			"|tipo:" .. Lab_num(Call("GetConsistType"), "%d") ..
			"|nx:" .. Lab_num(nx, "%.3f") .. "|ny:" .. Lab_num(ny, "%.3f") .. "|nz:" .. Lab_num(nz, "%.3f")
		if okh then d = d .. "|hora:" .. Lab_num(hora, "%.2f") end
		if okf then
			d = d .. "|far:" .. Lab_num(f1) .. "/" .. Lab_num(f2) .. "/" .. Lab_num(f3) .. "/" ..
				Lab_num(f4) .. "/" .. Lab_num(f5) .. "/" .. Lab_num(f6)
		else
			d = d .. "|far:error"
		end
		local oke, en, ed, el = pcall(Call, "GetNextStation", 0)
		d = d .. "|est_ok:" .. (oke and "1" or "0") .. "|est_n:" .. Lab_txt(en) ..
			"|est_d:" .. Lab_num(ed, "%.1f") .. "|est_l:" .. Lab_num(el, "%.1f")

		d = d .. Lab_carteles() .. Lab_senales() .. Lab_extrasCiclo()

		if gLab.mandos == 1 then
			local tm = Lab_reloj()
			for i = 1, table.getn(gLab.existentes) do
				local nombre = gLab.existentes[i]
				local okv, val = pcall(Call, "GetControlValue", nombre, 0)
				if okv then d = d .. "|c_" .. nombre .. ":" .. Lab_num(val) end
			end
			d = d .. "|ms_mandos:" .. Lab_num((Lab_reloj() - tm) * 1000, "%.2f")
		end
		d = d .. "|orden_seq:" .. string.format("%d", gLab.ordenSeq) .. "|orden_t:" .. Lab_num(gLab.ordenT, "%.2f") ..
			"|orden_n:" .. gLab.ordenN .. "|orden_rechazo:" .. gLab.ordenRechazo ..
			"|orden_rech_seq:" .. string.format("%d", gLab.rechazoSeq)
	end
	if gLab.scriptN > 0 then
		d = d .. "|script_n:" .. gLab.scriptN .. "|script_err:" .. gLab.scriptErr
	end
	d = d .. "|simt:" .. string.format("%.3f", simt)

	Lab_escribir(d)
	gLab.ms = (Lab_reloj() - t0) * 1000
	gLab.ultimaSimt = simt
end

function Lab_escribir(d)
	if gLab.escritura == "rename" then
		local f = io.open(LAB_F_TMP, "w")
		if not f then return end
		f:write(d)
		f:close()
		os.remove(LAB_F_CICLO)
		local ok = os.rename(LAB_F_TMP, LAB_F_CICLO)
		if ok then gLab.renameOk = 1 else gLab.renameOk = 0 end
	else
		local f = io.open(LAB_F_CICLO, "w")
		if f then
			f:write(d)
			f:close()
		end
	end
end

-- El envoltorio de la app llama al script original de la locomotora y después a getdata(): si el
-- original falla, el plugin no corre. Le pasa a la P42DC cuando una señal le manda un límite que no es
-- un número (R-02, 2026-12-12). El envoltorio guarda el original en estas globales ANTES de cargar
-- este fichero, así que aquí se protegen. El original se corta donde se cortaba; el fallo sale en
-- el ciclo (script_n, script_err).
function Lab_proteger(original)
	if type(original) ~= "function" then return original end
	return function(intervalo)
		local ok, err = pcall(original, intervalo)
		if not ok then
			gLab.scriptN = gLab.scriptN + 1
			gLab.scriptErr = Lab_txt(err)
		end
	end
end

previous_update = Lab_proteger(previous_update)
previous_MainUpdate = Lab_proteger(previous_MainUpdate)
previous_Run = Lab_proteger(previous_Run)

-- Punto de entrada. El juego llama a la función global `getdata()` del plugin unas 26 veces por
-- segundo y NUNCA a `Update` (sonda del 2026-12-12; el Update del Lua de V4 es código muerto).
-- Por eso `cada` cuenta llamadas a getdata, no frames.
function getdata()
	local ok, err = pcall(Lab_update)
	if not ok then Lab_error("getdata", err) end
end

function Lab_update()
	if gLab.inicio == 1 then
		-- Al arrancar: nada de la sesión anterior puede aplicarse (la orden lleva sesión).
		os.remove(LAB_F_ERROR)
		gLab.inicio = 0
	end
	gLab.frames = gLab.frames + 1
	if gLab.frames >= gLab.cada then
		Lab_ciclo()
		gLab.frames = 0
	end
end
