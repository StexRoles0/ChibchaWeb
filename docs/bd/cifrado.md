# Cifrado y Gestión de Claves de Tarjetas de Crédito (RNF-02)

## 1. Algoritmo y Estándar de Cifrado
El almacenamiento de los números de tarjeta de crédito en la tabla `tarjeta_credito` se realiza de forma estrictamente cifrada mediante la extensión nativa de PostgreSQL **`pgcrypto`**. 
* **Algoritmo simétrico:** AES-256 (`cipher-algo=aes256`).
* **Formato de codificación:** El resultado binario del cifrado PGP se codifica en **Base64** para garantizar su correcta persistencia en campos de tipo `TEXT`.
* **Estructura del dato almacenado:**  
  `base64(pgp_sym_encrypt(numero_tarjeta, CLAVE_PGP, 'cipher-algo=aes256'))`

## 2. Gestión y Resguardo de la Clave (`CLAVE_PGP`)
* La llave simétrica principal (`CLAVE_PGP`) se administra exclusivamente a través de variables de entorno inyectadas en tiempo de ejecución (configuradas en el archivo `.env` o en el bloque de entorno de los contenedores en `docker-compose.yml`).
* **Protección en logs:** Se configuró el motor de PostgreSQL con `log_statement = 'none'` para impedir que las sentencias que manipulan o transportan la clave queden impresas en los registros del servidor.

## 3. Procedimiento de Rotación de Claves (`pr_rotar_clave_tarjetas`)
Cuando se requiere actualizar la llave simétrica por políticas de seguridad, se ejecuta el procedimiento almacenado transaccional:
```sql
CALL pr_rotar_clave_tarjetas('clave_actual_temporal', 'nueva_clave_segura');
