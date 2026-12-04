# vigia

Vigía externo de los sitios de Worlock (dota2.ar, worlock.ar, La Caldera, La Cabina, gastos, Minecraft). Corre en GitHub Actions
cada 5 minutos, fuera de toda la infraestructura propia, y avisa a Discord (y al celular por ntfy) cuando algo deja de responder
dos veces seguidas y cuando vuelve. Solo usa direcciones públicas; los avisos usan secretos del repo.
