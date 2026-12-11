-- NexusSonda — plugin mínimo de diagnóstico (Fase L, R-02). Lua 5.0.2.
--
-- Responde a «¿el juego carga el script y llama a Update?» y, si NexusLab no arranca, por qué:
--   1. Al cargar, escribe plugins/NexusSonda_carga.txt (versión de Lua, librerías que hay).
--   2. Compila plugins/NexusLab_prueba.txt (copia de NexusLab.lua) con loadfile y lo ejecuta con
--      pcall: el error, si lo hay, va a NexusSonda_carga.txt. No se queda con su Update.
--   3. Cada 30 llamadas escribe plugins/NexusSonda_update.txt (si el juego llama a Update) y
--      plugins/NexusSonda_getdata.txt (si llama a getdata, como hace con el Lua de V4).

function Sonda_escribir(ruta, texto)
	local f = io.open(ruta, "w")
	if f then
		f:write(texto)
		f:close()
	end
end

function Sonda_hay(x)
	if x then return "1" end
	return "0"
end

local informe = "cargado:1|lua:" .. tostring(_VERSION) ..
	"|os:" .. Sonda_hay(os) .. "|os_clock:" .. Sonda_hay(os and os.clock) ..
	"|os_rename:" .. Sonda_hay(os and os.rename) .. "|os_time:" .. Sonda_hay(os and os.time) ..
	"|math_mod:" .. Sonda_hay(math and math.mod) .. "|gfind:" .. Sonda_hay(string and string.gfind) ..
	"|loadfile:" .. Sonda_hay(loadfile)
Sonda_escribir("plugins/NexusSonda_carga.txt", informe)

if loadfile then
	local trozo, errc = loadfile("plugins/NexusLab_prueba.txt")
	if trozo == nil then
		informe = informe .. "|lab_compila:0|lab_error:" .. tostring(errc)
	else
		local ok, erre = pcall(trozo)
		informe = informe .. "|lab_compila:1|lab_ejecuta:" .. Sonda_hay(ok)
		if not ok then informe = informe .. "|lab_error:" .. tostring(erre) end
	end
	Sonda_escribir("plugins/NexusSonda_carga.txt", informe)
end

gSonda = { frames = 0, getdata = 0 }

-- Se define después de cargar NexusLab, así el Update que queda es el de la sonda.
function Update(frameDeltaTime)
	gSonda.frames = gSonda.frames + 1
	if math.mod(gSonda.frames, 30) == 0 then
		local okt, simt = pcall(Call, "GetSimulationTime", 0)
		local okl, llave = pcall(Call, "GetIsEngineWithKey")
		Sonda_escribir("plugins/NexusSonda_update.txt",
			"frames:" .. gSonda.frames .. "|dt:" .. tostring(frameDeltaTime) ..
			"|simt:" .. tostring(okt and simt) .. "|llave:" .. tostring(okl and llave))
	end
end

-- ¿Llama el juego a getdata directamente? (V4 la define global; NexusLab no la tenía.)
function getdata()
	gSonda.getdata = gSonda.getdata + 1
	if math.mod(gSonda.getdata, 30) == 1 then
		local okt, simt = pcall(Call, "GetSimulationTime", 0)
		Sonda_escribir("plugins/NexusSonda_getdata.txt",
			"llamadas:" .. gSonda.getdata .. "|update:" .. gSonda.frames .. "|simt:" .. tostring(okt and simt))
	end
end
