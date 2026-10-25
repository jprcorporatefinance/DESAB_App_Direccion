-- Usuario de SÓLO LECTURA para DESAB · Gestión integral.
-- Correr en la réplica MySQL del ERP con un usuario administrador. Reemplazar la red del servidor y la clave.
-- (Si ya existe business.intelligence con GRANT SELECT ON gestion.*, se puede usar ese y saltear este paso.)
CREATE USER 'desab_gestion_ro'@'10.%' IDENTIFIED BY 'CAMBIAR_POR_UNA_CLAVE_FUERTE';
GRANT SELECT ON gestion.* TO 'desab_gestion_ro'@'10.%';
FLUSH PRIVILEGES;
-- La plataforma además abre cada conexión en modo READ ONLY y filtra las consultas: no puede escribir en el ERP.
