# Primer Capítulo - Financial Time Series and Their Characteristics

> **Referencia base:** Ruey S. Tsay, *Analysis of Financial Time Series* (2.ª edición, 2005), Capítulo 1, pp. 1–23.

## 1. Título del capítulo

**Chapter 1: Financial Time Series and Their Characteristics**

## 2. Objetivo o idea principal del capítulo

El objetivo fundamental del capítulo es sentar las bases conceptuales, matemáticas y empíricas para el estudio econométrico de las series temporales financieras. La idea central es que, a diferencia de otras áreas del análisis de series temporales, el análisis financiero involucra un elemento inherente de **incertidumbre** tanto en la teoría como en los datos empíricos (por ejemplo, la volatilidad de los activos no es directamente observable), lo que otorga a la teoría y los métodos estadísticos un papel esencial. Para abordar esta complejidad, el capítulo introduce las distintas definiciones de **retornos de activos**, revisa sus **propiedades distribucionales y empíricas**, y presenta los principales **procesos y series financieras** que motivan el desarrollo de los modelos econométricos del resto del libro.

## 3. Resumen general

El capítulo abre situando el análisis de series temporales financieras como una disciplina altamente empírica respaldada por fundamentos teóricos, orientada a la teoría y práctica de la valoración de activos a lo largo del tiempo. Asimismo, ofrece un mapa general del libro que conecta las características empíricas iniciales con los capítulos posteriores: modelos lineales y raíz unitaria (Cap. 2), heterocedasticidad condicional y volatilidad (Cap. 3), no linealidad y redes neuronales (Cap. 4), datos de alta frecuencia y microestructura de mercado (Cap. 5), modelos en tiempo continuo, lema de Itô y Black-Scholes (Cap. 6), valores extremos y *Value at Risk* (Cap. 7), series multivariadas y cointegración (Cap. 8), modelos de factores y reducción de dimensión (Cap. 9), volatilidad multivariada (Cap. 10), modelos de espacio de estados y filtro de Kalman (Cap. 11) y métodos *Markov chain Monte Carlo* o MCMC (Cap. 12).

A partir de este encuadre, el contenido del capítulo se organiza en tres secciones principales:

* **Sección 1.1 (*Asset Returns*):** Explica por qué se analizan retornos en lugar de precios y formaliza sus variantes: retorno simple de un periodo y multiperiodo, retorno anualizado, capitalización continua, retorno continuamente compuesto (logarítmico), retorno de portafolio, ajuste por dividendos y retorno en exceso, además de aclarar el funcionamiento de las posiciones largas y cortas.
* **Sección 1.2 (*Distributional Properties of Returns*):** Repasa los fundamentos probabilísticos (distribuciones conjuntas, marginales y condicionales, cuantiles, momentos, asimetría, curtosis y pruebas de normalidad como Jarque-Bera), formula el marco general de la distribución conjunta y condicional de retornos univariados y multivariados, evalúa cuatro candidatos para la distribución marginal (normal, lognormal, estable y mezclas de normales), deriva la función de verosimilitud y analiza evidencia empírica con datos históricos del CRSP.
* **Sección 1.3 (*Processes Considered*):** Amplía el enfoque más allá de los retornos para incluir el proceso de volatilidad, el comportamiento de los valores extremos y otras series temporales financieras relevantes como tasas de interés, tipos de cambio, rendimientos de bonos y ganancias trimestrales por acción.

## 4. Conceptos clave y definiciones

* **Análisis de series temporales financieras:** Disciplina centrada en la teoría y práctica de la valoración de activos a lo largo del tiempo, caracterizada por la presencia de incertidumbre tanto en la teoría financiera como en las series empíricas.
* **Retorno simple bruto y neto de un periodo ($1 + R_t$ y $R_t$):** Medida relativa del cambio de precio de un activo entre $t-1$ y $t$ (sin dividendos).
* **Retorno compuesto o multiperiodo ($R_t[k]$):** Retorno obtenido al mantener un activo durante $k$ periodos consecutivos; el retorno bruto multiperiodo equivale al producto de los $k$ retornos brutos de un periodo.
* **Retorno anualizado:** Media geométrica de los $k$ retornos brutos anuales de un periodo, menos uno, utilizada para comparar rendimientos cuando el activo se mantiene $k$ años.
* **Capitalización continua:** Límite del proceso de acumulación de intereses cuando el número de pagos anuales $m$ tiende a infinito, produciendo el factor exponencial $\exp(r \times n)$.
* **Retorno continuamente compuesto o *log return* ($r_t$):** Logaritmo natural del retorno simple bruto de un activo, equivalente a la primera diferencia del logaritmo natural del precio ($p_t - p_{t-1}$).
* **Retorno de portafolio ($R_{p,t}$):** Promedio ponderado de los retornos simples de los $N$ activos que conforman el portafolio, usando como pesos $w_i$ la proporción del valor invertido en cada activo.
* **Retorno en exceso ($Z_t, z_t$):** Diferencia entre el retorno de un activo y el retorno de un activo de referencia (frecuentemente libre de riesgo, como una letra del Tesoro de EE. UU. a corto plazo). En finanzas se interpreta como el pago de un portafolio de arbitraje con inversión inicial neta nula (posición larga en el activo y corta en el de referencia).
* **Posición larga (*long position*):** Propiedad directa del activo financiero.
* **Posición corta (*short position*):** Venta de un activo que no se posee, tomando prestadas las acciones de un inversionista con la obligación futura de recomprar exactamente el mismo número de acciones para devolverlas, además de compensar al prestamista por cualquier dividendo en efectivo pagado durante la vigencia de la posición.
* **Función de distribución acumulada (CDF) y cuantil $p$-ésimo:** Para una variable escalar $X$, $F_X(x) = P(X \le x; \theta)$ es no decreciente con límites $0$ en $-\infty$ y $1$ en $+\infty$; el cuantil $x_p$ es el menor número real tal que $p \le F_X(x_p)$.
* **Asimetría (*skewness*) y curtosis (*kurtosis*):** Tercer y cuarto momentos centrales normalizados, que miden respectivamente la simetría respecto a la media y el grosor de las colas de una distribución.
* **Exceso de curtosis ($K(x) - 3$):** Diferencia entre la curtosis de una distribución y la curtosis de la distribución normal ($3$). Una distribución con exceso de curtosis positivo tiene colas pesadas (*heavy tails*) y se denomina **leptocúrtica**; si es negativo, tiene colas cortas y se denomina **platicúrtica**.
* **Hipótesis de caminata aleatoria (*random-walk hypothesis*):** Versión distribucional según la cual la distribución condicional del retorno es igual a su distribución marginal ($F(r_{it} \mid r_{i,t-1}, \dots, r_{i1}) = F(r_{it})$), implicando independencia temporal y falta de predictibilidad.
* **Proceso de volatilidad:** Evolución de la varianza condicional de los retornos a lo largo del tiempo.
* **Valores extremos (*extremes*):** Retornos positivos o negativos de gran magnitud; los extremos negativos son críticos para la gestión de riesgos y los positivos son críticos para quienes mantienen posiciones cortas.

## 5. Características principales de las series temporales financieras

Según el análisis teórico y la evidencia empírica presentada en el capítulo (particularmente en la Tabla 1.2, la Tabla 1.3 y las Figuras 1.2 a 1.6), las series temporales financieras exhiben las siguientes propiedades fundamentales:

1. **Incertidumbre y latencia de variables clave:** La volatilidad de una serie de retornos no es directamente observable y admite distintas definiciones.
2. **Preferencia por retornos frente a precios:** Siguiendo a Campbell, Lo y MacKinlay (1997), se analizan retornos por dos razones: (a) constituyen un resumen completo y libre de escala (*scale-free*) de la oportunidad de inversión para el inversionista promedio, y (b) poseen propiedades estadísticas más atractivas y manejables que las series de precios.
3. **Colas pesadas (leptocurtosis) y no normalidad:**
   * Los retornos diarios de índices de mercado y acciones individuales presentan un elevado exceso de curtosis positivo.
   * En frecuencia mensual, los índices de mercado presentan mayor exceso de curtosis que las acciones individuales.
   * La densidad empírica de los retornos (como en el caso de IBM) muestra un pico más alto alrededor de la media, es más estrecha en el cuerpo y tiene colas más gruesas (soporte más amplio) que una distribución normal con igual media y desviación estándar.
   * La mayoría de las demás series financieras analizadas (bonos y tasas de interés) también exhiben exceso de curtosis positivo.
4. **Media cercana a cero en alta frecuencia:** La media de los retornos diarios es próxima a cero, mientras que la media de los retornos mensuales es ligeramente mayor.
5. **Comportamiento de la dispersión (desviación estándar):**
   * Los retornos mensuales tienen desviaciones estándar más altas que los diarios.
   * En retornos diarios, los índices de mercado exhiben menor desviación estándar que las acciones individuales, lo cual concuerda con la intuición financiera (diversificación).
6. **Asimetría moderada:** Aunque estadísticamente puede detectarse asimetría en series específicas, en términos generales la asimetría no constituye un problema grave ni en retornos diarios ni en mensuales.
7. **Similitud empírica entre retornos simples y logarítmicos:** Las estadísticas descriptivas y las gráficas temporales muestran que las diferencias entre retornos simples y logarítmicos no son sustanciales en la práctica.
8. **Agrupamiento de volatilidad (*volatility clustering*):** La variabilidad de los retornos cambia a lo largo del tiempo y tiende a presentarse en racimos o clústeres.
9. **Presencia de valores extremos significativos:** Los mínimos y máximos observados en retornos de acciones, índices y cambios en tipos de cambio pueden ser muy grandes (cambios ocasionales de gran magnitud).
10. **Discreción en datos de alta frecuencia:** A nivel transaccional (*tick-by-tick*), los precios cambian en múltiplos de un tamaño mínimo de variación (*tick size*), por lo que los retornos dejan de ser estrictamente variables continuas.
11. **Relaciones con el plazo al vencimiento en renta fija:**
    * En **tasas de interés del Tesoro**, la media muestral es proporcional al plazo de vencimiento, mientras que la desviación estándar muestral es inversamente proporcional al plazo (tasas de menor plazo, como la de 1 año, son más volátiles que la de 10 años, aunque se mueven al unísono).
    * En **retornos de bonos**, la desviación estándar muestral se relaciona positivamente con el plazo de vencimiento, mientras que la media muestral se mantiene estable en todos los vencimientos.

## 6. Explicación de conceptos técnicos relevantes y fórmulas

### 6.1. Definiciones y relaciones de retornos

Sea $P_t$ el precio de un activo en el instante $t$ (inicialmente sin pago de dividendos):

* **Retorno simple bruto de un periodo** (Ec. 1.1) y **retorno simple neto** (Ec. 1.2):
$$1 + R_t = \frac{P_t}{P_{t-1}} \quad \Longleftrightarrow \quad P_t = P_{t-1}(1 + R_t)$$
$$R_t = \frac{P_t}{P_{t-1}} - 1 = \frac{P_t - P_{t-1}}{P_{t-1}}$$

* **Retorno simple bruto y neto de $k$ periodos:**
$$1 + R_t[k] = \frac{P_t}{P_{t-k}} = \prod_{j=0}^{k-1}(1 + R_{t-j}), \qquad R_t[k] = \frac{P_t - P_{t-k}}{P_{t-k}}$$

* **Retorno anualizado** (para un activo mantenido $k$ años) y su **aproximación de Taylor de primer orden** (Ec. 1.3):
$$\text{Annualized}\{R_t[k]\} = \left[\prod_{j=0}^{k-1}(1 + R_{t-j})\right]^{1/k} - 1 = \exp\left[\frac{1}{k}\sum_{j=0}^{k-1}\ln(1 + R_{t-j})\right] - 1$$
$$\text{Annualized}\{R_t[k]\} \approx \frac{1}{k}\sum_{j=0}^{k-1} R_{t-j}$$

* **Valor futuro y valor presente bajo capitalización continua** (Ecs. 1.4 y 1.5), con capital inicial $C$, tasa anual $r$ y plazo de $n$ años:
$$A = C \exp(r \times n), \qquad C = A \exp(-r \times n)$$

* **Retorno continuamente compuesto o *log return*** (Ec. 1.6), con $p_t = \ln(P_t)$:
$$r_t = \ln(1 + R_t) = \ln\frac{P_t}{P_{t-1}} = p_t - p_{t-1}$$

* **Agregación temporal de retornos logarítmicos:** El retorno logarítmico multiperiodo es simplemente la suma de los retornos de un periodo:
$$r_t[k] = \ln(1 + R_t[k]) = r_t + r_{t-1} + \dots + r_{t-k+1}$$

* **Conversión entre retornos simples y logarítmicos (desarrollo paso a paso):**
  Partiendo de la definición del retorno logarítmico $r_t = \ln(1 + R_t)$ y aplicando la función exponencial a ambos lados para recuperar el retorno simple bruto, se obtiene $1 + R_t = e^{r_t}$, de donde surge la equivalencia exacta en decimales:
$$r_t = \ln(1 + R_t), \qquad R_t = e^{r_t} - 1$$
  Esta relación garantiza automáticamente que, incluso si $r_t$ puede tomar cualquier valor real ($-\infty < r_t < \infty$), el retorno simple cumple su cota inferior natural $R_t > -1$ porque $e^{r_t} > 0$.

  Cuando los retornos $R_t$ y $r_t$ se expresan en **porcentajes** (multiplicados por $100$), las fórmulas de conversión se ajustan escalando por $100$:
$$r_t = 100 \ln\left(1 + \frac{R_t}{100}\right), \qquad R_t = 100\left(e^{r_t/100} - 1\right)$$

  *Aplicación directa (Ejemplo 1.1 del texto):* Si un activo tiene un retorno logarítmico mensual de $r_t = 4.46\%$, su retorno simple mensual exacto es:
$$R_t = 100\left[\exp\left(\frac{4.46}{100}\right) - 1\right] = 4.56\%$$
  Y si los retornos logarítmicos mensuales dentro de un trimestre son $4.46\%$, $-7.34\%$ y $10.77\%$, la agregación temporal aditiva produce directamente el retorno logarítmico trimestral:
$$r_t[3] = (4.46 - 7.34 + 10.77)\% = 7.89\%$$

* **Retorno de portafolio** (con $N$ activos y pesos $w_i$):
$$R_{p,t} = \sum_{i=1}^{N} w_i R_{it}, \qquad r_{p,t} \approx \sum_{i=1}^{N} w_i r_{it} \quad (\text{si } R_{it} \text{ son pequeños})$$

* **Ajuste por pago de dividendos ($D_t$)** (donde $P_t$ no incluye el dividendo):
$$R_t = \frac{P_t + D_t}{P_{t-1}} - 1, \qquad r_t = \ln(P_t + D_t) - \ln(P_{t-1})$$

* **Retorno en exceso** respecto a un activo de referencia con retornos $R_{0t}$ y $r_{0t}$ (Ec. 1.7):
$$Z_t = R_t - R_{0t}, \qquad z_t = r_t - r_{0t}$$

### 6.2. Distribuciones estadísticas, momentos y pruebas de normalidad

Para vectores aleatorios continuos $X = (X_1, \dots, X_k)'$ y $Y = (Y_1, \dots, Y_q)'$ con vector de parámetros $\theta$:

* **Distribución conjunta, marginal y condicional** (Ecs. 1.8 y 1.9):
$$F_{X,Y}(x, y; \theta) = P(X \le x, Y \le y; \theta) = \int_{-\infty}^{x}\int_{-\infty}^{y} f_{x,y}(w, z; \theta)\,dz\,dw$$
$$F_X(x; \theta) = F_{X,Y}(x, \infty, \dots, \infty; \theta), \qquad x_p = \inf_x \{x \mid p \le F_X(x)\}$$
$$f_{x\mid y}(x; \theta) = \frac{f_{x,y}(x, y; \theta)}{f_y(y; \theta)}, \qquad f_y(y; \theta) = \int_{-\infty}^{\infty} f_{x,y}(x, y; \theta)\,dx$$
$$f_{x,y}(x, y; \theta) = f_{x\mid y}(x; \theta) \times f_y(y; \theta)$$
  Los vectores $X$ y $Y$ son independientes si y solo si $f_{x\mid y}(x; \theta) = f_x(x; \theta)$, en cuyo caso $f_{x,y}(x, y; \theta) = f_x(x; \theta)f_y(y; \theta)$.

* **Momentos teóricos de una variable aleatoria continua $X$:**
  * Momento de orden $l$: $m_l' = E(X^l) = \int_{-\infty}^{\infty} x^l f(x)\,dx$ (para $l=1$, media $\mu_x$).
  * Momento central de orden $l$: $m_l = E[(X - \mu_x)^l] = \int_{-\infty}^{\infty} (x - \mu_x)^l f(x)\,dx$ (para $l=2$, varianza $\sigma_x^2$ y desviación estándar $\sigma_x$).
  * Asimetría y curtosis:
$$S(x) = E\left[\frac{(X - \mu_x)^3}{\sigma_x^3}\right], \qquad K(x) = E\left[\frac{(X - \mu_x)^4}{\sigma_x^4}\right]$$

* **Estimadores muestrales** para una muestra $\{x_1, \dots, x_T\}$ (Ecs. 1.10–1.13):
$$\hat{\mu}_x = \frac{1}{T}\sum_{t=1}^{T} x_t, \qquad \hat{\sigma}_x^2 = \frac{1}{T-1}\sum_{t=1}^{T}(x_t - \hat{\mu}_x)^2$$
$$\hat{S}(x) = \frac{1}{(T-1)\hat{\sigma}_x^3}\sum_{t=1}^{T}(x_t - \hat{\mu}_x)^3, \qquad \hat{K}(x) = \frac{1}{(T-1)\hat{\sigma}_x^4}\sum_{t=1}^{T}(x_t - \hat{\mu}_x)^4$$

* **Pruebas asintóticas de normalidad:** Bajo normalidad, $\hat{S}(x) \stackrel{a}{\sim} N(0, 6/T)$ y $\hat{K}(x) - 3 \stackrel{a}{\sim} N(0, 24/T)$ (Snedecor y Cochran, 1980). Esto permite contrastar individualmente $H_0: S(r) = 0$ y $H_0: K(r) - 3 = 0$, así como de forma conjunta mediante la prueba de **Jarque y Bera (1987)**:
$$t_S = \frac{\hat{S}(r)}{\sqrt{6/T}}, \qquad t_K = \frac{\hat{K}(r) - 3}{\sqrt{24/T}}, \qquad JB = \frac{\hat{S}^2(r)}{6/T} + \frac{(\hat{K}(r) - 3)^2}{24/T} \stackrel{a}{\sim} \chi_2^2$$
  Se rechaza $H_0$ al nivel de significancia $\alpha$ si $|t| > Z_{\alpha/2}$ o si el valor $p$ es menor que $\alpha$.

### 6.3. Marco distribucional de retornos, modelos marginales y verosimilitud

* **Distribución conjunta general** para $N$ activos en $T$ periodos con vector de estado económico $Y$ (Ec. 1.14):
$$F_r(r_{11}, \dots, r_{N1}; r_{12}, \dots, r_{N2}; \dots; r_{1T}, \dots, r_{NT}; Y; \theta)$$

* **Partición temporal univariada** para el activo $i$ (Ecs. 1.15 y 1.16):
$$F(r_{i1}, \dots, r_{iT}; \theta) = F(r_{i1})\prod_{t=2}^{T} F(r_{it} \mid r_{i,t-1}, \dots, r_{i1})$$
$$f(r_{i1}, \dots, r_{iT}; \theta) = f(r_{i1}; \theta)\prod_{t=2}^{T} f(r_{it} \mid r_{i,t-1}, \dots, r_{i1}; \theta)$$
  Esta factorización resalta que el problema central es especificar cómo evoluciona la distribución condicional a lo largo del tiempo.

* **Relación lognormal–normal** (Ec. 1.17): Si $r_t \stackrel{\text{iid}}{\sim} N(\mu, \sigma^2)$, entonces $R_t$ es lognormal con:
$$E(R_t) = \exp\left(\mu + \frac{\sigma^2}{2}\right) - 1, \qquad \text{Var}(R_t) = \exp(2\mu + \sigma^2)\left[\exp(\sigma^2) - 1\right]$$
  Inversamente, dados la media $m_1$ y varianza $m_2$ de un retorno simple lognormal $R_t$:
$$E(r_t) = \ln\left(\frac{m_1 + 1}{\sqrt{1 + m_2 / (1 + m_1)^2}}\right), \qquad \text{Var}(r_t) = \ln\left(1 + \frac{m_2}{(1 + m_1)^2}\right)$$

* **Mezcla finita de distribuciones normales y distribución de Cauchy:**
  * Mezcla finita: $r_t \sim (1 - X)N(\mu, \sigma_1^2) + X N(\mu, \sigma_2^2)$, donde $X \sim \text{Bernoulli}(\alpha)$ con $0 < \alpha < 1$, $\sigma_1^2$ pequeña y $\sigma_2^2$ relativamente grande (asigna mayor masa a las colas manteniendo momentos de orden superior finitos).
  * Distribución de Cauchy (ejemplo de distribución estable no normal, simétrica respecto a su mediana pero con varianza infinita):
$$f(x) = \frac{1}{\pi(1 + x^2)}, \qquad -\infty < x < \infty$$

* **Retornos multivariados:** Para $r_t = (r_{1t}, \dots, r_{Nt})'$ o un vector aleatorio $X = (X_1, \dots, X_p)'$, el vector de medias, la matriz de covarianzas y sus estimadores muestrales consistentes (si $\Sigma_x$ existe) son:
$$E(X) = \mu_x = [E(X_1), \dots, E(X_p)]', \qquad \text{Cov}(X) = \Sigma_x = E[(X - \mu_x)(X - \mu_x)']$$
$$\hat{\mu}_x = \frac{1}{T}\sum_{t=1}^{T} x_t, \qquad \hat{\Sigma}_x = \frac{1}{T-1}\sum_{t=1}^{T}(x_t - \hat{\mu}_x)(x_t - \hat{\mu}_x)'$$

* **Función de verosimilitud y log-verosimilitud** (Ec. 1.18): Si $f(r_t \mid r_{t-1}, \dots, r_1; \theta) \sim N(\mu_t, \sigma_t^2)$, el estimador de máxima verosimilitud (MLE) de $\theta$ maximiza:
$$f(r_1, \dots, r_T; \theta) = f(r_1; \theta)\prod_{t=2}^{T}\frac{1}{\sqrt{2\pi}\sigma_t}\exp\left(\frac{-(r_t - \mu_t)^2}{2\sigma_t^2}\right)$$
$$\ln f(r_1, \dots, r_T; \theta) = \ln f(r_1; \theta) - \frac{1}{2}\sum_{t=2}^{T}\left(\ln(2\pi) + \ln(\sigma_t^2) + \frac{(r_t - \mu_t)^2}{\sigma_t^2}\right)$$

## 7. Ejemplos o casos mencionados en el texto

### Ejemplos y casos prácticos

* **Efecto de la frecuencia de capitalización (Tabla 1.1):** Con un depósito inicial de $\$1.00$ al $10\%$ anual durante 1 año, el valor neto pasa de $\$1.10000$ (anual, $m=1$) a $\$1.10250$ (semestral, $m=2$), $\$1.10381$ (trimestral, $m=4$), $\$1.10471$ (mensual, $m=12$), $\$1.10506$ (semanal, $m=52$), $\$1.10516$ (diaria, $m=365$) y converge a $\$1.10517$ ($\exp(0.1)$, redondeado a $\$1.1052$ en el texto) bajo capitalización continua.
* **Ejemplo 1.1 (Conversión y agregación de *log returns*):** Si el retorno logarítmico mensual es $4.46\%$, el retorno simple mensual correspondiente es $100[\exp(4.46/100) - 1] = 4.56\%$. Si los retornos logarítmicos mensuales de un trimestre son $4.46\%$, $-7.34\%$ y $10.77\%$, el retorno logarítmico trimestral es simplemente su suma: $(4.46 - 7.34 + 10.77)\% = 7.89\%$.
* **Ejemplo 1.2 y demostraciones en SCA y S-Plus (Retornos diarios de IBM):** Usando el archivo `d-ibmvwewsp6203.txt` ($T = 10\,446$ observaciones de retornos simples diarios de IBM expresados en porcentaje), ambos paquetes arrojan media $= 0.0523\%$, desviación estándar $= 1.6481\%$, mínimo $= -22.96\%$, mediana $= 0\%$ y máximo $= 13.16\%$. SCA reporta exceso de curtosis $= 10.2144$ (mientras que S-Plus reporta curtosis estándar $= 13.22$), evidenciando colas pesadas. Con asimetría muestral $= 0.0775$ y error estándar $= 0.0240$, el estadístico de prueba es $t = 0.0775 / 0.024 = 3.23$ (valor $p \approx 0.001$), rechazando la simetría al $5\%$ y señalando sesgo positivo en el ejemplo de salida de software.
* **Decimalización en NYSE y AMEX:** Para ilustrar la discreción de los retornos de alta frecuencia, se documenta que el *tick size* en el NYSE fue de $1/8$ de dólar antes de julio de 1997 y de $1/16$ entre julio de 1997 y enero de 2001. El 28 de agosto de 2000 comenzaron programas piloto de precios decimales (7 acciones en NYSE; 6 acciones y 2 clases de opciones en AMEX), ampliados en NYSE con 57 acciones el 25 de septiembre y 94 el 4 de diciembre de 2000, hasta la migración total a decimales el 29 de enero de 2001.

### Descripción y relevancia de tablas y figuras del capítulo

* **Tabla 1.1 (*Illustration of the Effects of Compounding*):** Muestra la evolución del valor neto de $\$1.00$ al $10\%$ anual según la frecuencia de pago. Su relevancia es visualizar la convergencia al límite de capitalización continua $\exp(0.1)$.
* **Tabla 1.2 (*Descriptive Statistics for Daily and Monthly Simple and Log Returns*):** Presenta estadísticas descriptivas (media, desviación estándar, asimetría, exceso de curtosis, mínimo y máximo en porcentaje, hasta el 31 de diciembre de 2003, datos CRSP con dividendos) de tres índices (S&P compuesto, CRSP *value-weighted* [VW] y *equal-weighted* [EW]) y cinco acciones (IBM, Intel, 3M, Microsoft y Citi-Group). Permite fundamentar las seis regularidades empíricas clave sobre curtosis, volatilidad, media y similitud entre retornos simples y logarítmicos.
* **Tabla 1.3 (*Descriptive Statistics of Selected U.S. Financial Time Series*):** Resume las estadísticas descriptivas de retornos mensuales de portafolios de bonos Fama (CRSP, 1952–2003, $T=624$, plazos de 1–12 a 61–120 meses), tasas mensuales del Tesoro de EE. UU. (Reserva Federal de St. Louis, 1953–2004, $T=612$, plazos de 1 a 10 años) y tasas semanales de letras del Tesoro a 3 y 6 meses. Permite contrastar cómo la media y la volatilidad varían con el plazo al vencimiento en tasas frente a retornos de bonos.
* **Figura 1.1:** Compara las funciones de densidad de la normal estándar $N(0,1)$, una mezcla finita $(1-X)N(0,1) + X N(0,16)$ con $P(X=1)=0.05$, y la distribución de Cauchy. Demuestra visualmente la jerarquía del grosor de colas: $\text{Cauchy} > \text{Mezcla finita} > \text{Normal estándar}$.
* **Figuras 1.2 y 1.3:** Gráficos temporales (*time plots*) de los retornos mensuales simples y logarítmicos de IBM (Fig. 1.2) y del índice *value-weighted* (Fig. 1.3) entre enero de 1926 y diciembre de 2003. Evidencian dos hechos: el patrón visual de retornos simples y logarítmicos es muy similar, y la variabilidad cambia en el tiempo formando clústeres de volatilidad.
* **Figura 1.4:** Superpone la densidad empírica (línea continua) y la densidad normal teórica (línea punteada) de los retornos mensuales simples y logarítmicos de IBM (1926–2003). Constituye prueba visual directa contra el supuesto de normalidad: la distribución empírica es más alta y estrecha en el centro, pero con colas más pesadas.
* **Figura 1.5:** Gráficos temporales de las tasas mensuales del Tesoro de EE. UU. a 10 años y 1 año (1953–2004). Ilustra el comovimiento estrecho entre tasas de distintos plazos y la mayor volatilidad de la tasa de corto plazo (1 año).
* **Figura 1.6:** Tipo de cambio diario dólar estadounidense / yen japonés (enero de 2000 a marzo de 2004) en niveles y en cambios diarios. Ilustra la evolución de una serie cambiaria y la presencia ocasional de saltos o cambios diarios de gran magnitud.

## 8. Tablas comparativas y esquemas de síntesis

### 8.1. Comparación entre retorno simple ($R_t$) y retorno logarítmico ($r_t$)

| Criterio | Retorno simple ($R_t$) | Retorno logarítmico ($r_t$) |
| :--- | :--- | :--- |
| **Definición (sin dividendos)** | $R_t = \frac{P_t - P_{t-1}}{P_{t-1}}$ | $r_t = \ln(1 + R_t) = p_t - p_{t-1}$ |
| **Agregación temporal ($k$ periodos)** | Multiplicativa: $1 + R_t[k] = \prod_{j=0}^{k-1}(1 + R_{t-j})$ | Aditiva: $r_t[k] = \sum_{j=0}^{k-1} r_{t-j}$ |
| **Agregación transversal (portafolio)** | Exacta: $R_{p,t} = \sum_{i=1}^{N} w_i R_{it}$ | Aproximada: $r_{p,t} \approx \sum_{i=1}^{N} w_i r_{it}$ (solo si $R_{it}$ son pequeños) |
| **Cota inferior** | $-1$ (o $-100\%$) | Sin cota inferior ($-\infty < r_t < \infty$) |
| **Manejabilidad estadística** | Menos tratable bajo agregación temporal | Más tratable (sumas preservan normalidad y simplifican modelos) |
| **Diferencia empírica en datos** | Muy similar a $r_t$ en estadísticas y series temporales | Muy similar a $R_t$ en estadísticas y series temporales |

### 8.2. Comparación de distribuciones marginales propuestas para retornos

| Distribución | Variable modelada | Ventajas principales | Limitaciones principales |
| :--- | :--- | :--- | :--- |
| **Normal** | Retorno simple $R_t$ (iid) | Propiedades estadísticas altamente tratables. | No respeta la cota inferior $-1$; $R_t[k]$ no es normal (es un producto); no captura el exceso de curtosis positivo. |
| **Lognormal** | $r_t \stackrel{\text{iid}}{\sim} N(\mu,\sigma^2) \Rightarrow R_t$ lognormal | $r_t[k]$ permanece normal; respeta $R_t \ge -1$ mediante $1+R_t=\exp(r_t)$; útil para pronósticos de $R_t$ desde $r_t$. | Inconsistente con el exceso de curtosis positivo observado históricamente en acciones. |
| **Estable** (ej. Cauchy) | Retorno logarítmico $r_t$ | Cerrada (estable) bajo adición; capaz de capturar exceso de curtosis y colas muy pesadas. | Las estables no normales tienen **varianza infinita** (en conflicto con la mayoría de las teorías financieras); modelización estadística difícil. |
| **Mezcla de normales** (de escala o finita) | Retorno logarítmico $r_t$ | Mantiene tratabilidad de la normal; posee momentos de orden superior finitos; captura exceso de curtosis. | Difícil estimación de los parámetros de mezcla (como $\alpha$ en la mezcla finita). |

### 8.3. Mapeo entre características empíricas (Tabla 1.2) y estructura del libro

```text
Características empíricas de las series financieras (Capítulo 1)
├── Primeros cuatro momentos univariados (media, varianza, asimetría, curtosis) ──► Capítulos 2–4
├── Datos con intervalos de tiempo muy pequeños (alta frecuencia / microestructura) ──► Capítulo 5
├── Introducción a las finanzas matemáticas (tiempo continuo / opciones)           ──► Capítulo 6
├── Comportamiento de retornos extremos (mínimos y máximos / gestión de riesgos)   ──► Capítulo 7
└── Momentos y relaciones dinámicas entre múltiples activos                        ──► Capítulos 8 y 10
```

## 9. Limitaciones, supuestos o advertencias importantes

* **Inobservabilidad de la volatilidad:** La volatilidad de un retorno no se observa directamente y carece de una única definición universal, lo que introduce incertidumbre estructural en el análisis empírico.
* **Precisión limitada en aproximaciones lineales:**
  * La aproximación aritmética del retorno anualizado mediante expansión de Taylor de primer orden ($\frac{1}{k}\sum R_{t-j}$) puede no tener precisión suficiente en ciertas aplicaciones.
  * La aproximación $r_{p,t} \approx \sum_{i=1}^N w_i r_{it}$ para el retorno logarítmico de un portafolio solo es válida cuando los retornos simples $R_{it}$ son pequeños en magnitud.
* **Riesgo de omitir intervalos temporales y dividendos:** Si no se especifica el intervalo de un retorno, se asume implícitamente que es anual. Además, si el activo paga dividendos y estos no están incorporados en $P_t$, omitir $D_t$ distorsiona la medición del retorno.
* **Obligaciones específicas de ventas en corto:** Quien mantiene una posición corta debe devolver igual número de acciones (no igual monto en dólares) y cubrir con recursos propios los dividendos en efectivo al prestamista; además, queda expuesto críticamente a retornos extremos positivos.
* **Diferencia entre convenciones de software:** Al calcular estadísticas descriptivas, distintos paquetes usan definiciones diferentes (por ejemplo, SCA reporta **exceso de curtosis**, mientras que S-Plus reporta la **curtosis** sin restar 3).
* **Limitación práctica de la distribución conjunta general:** Aunque la Ec. (1.14) provee un marco unificador completo, es demasiado general para tener valor práctico directo; en muchos estudios el vector de estado $Y$ se asume dado y el análisis se concentra en distribuciones condicionales más específicas.
* **Quiebre del supuesto de continuidad en alta frecuencia:** Tratar los retornos como variables aleatorias continuas es habitual en índices o datos de baja frecuencia, pero falla en datos *tick-by-tick* debido a la discreción impuesta por el *tick size*.
* **Insuficiencia de las distribuciones marginales frente a las condicionales:** La partición temporal (Ec. 1.16) muestra que las distribuciones condicionales son más relevantes que las marginales para estudiar la dinámica de retornos, aunque las marginales sigan siendo más fáciles de estimar y cercanas a las condicionales cuando la correlación serial empírica es débil.
* **Existencia de momentos:** La consistencia de los estimadores muestrales (como $\hat{\mu}_x$ y $\hat{\Sigma}_x$) y la validez de las definiciones de momentos requieren que las esperanzas y covarianzas teóricas existan y sean finitas, condición que se viola en distribuciones estables no normales como la de Cauchy.
* **Inconsistencia del supuesto de normalidad:** La evidencia empírica (Tabla 1.2, Ejemplo 1.2 y Figura 1.4) muestra sistemáticamente leptocurtosis que cuestiona la normalidad de los retornos de activos.

## 10. Conclusiones o ideas clave para recordar

* **La incertidumbre estadística define la disciplina:** La naturaleza estocástica de los mercados y la inobservabilidad de la volatilidad hacen indispensable la estadística y la econometría para valorar activos y gestionar riesgos.
* **Los retornos logarítmicos simplifican el análisis temporal, pero los simples simplifican los portafolios:** El *log return* convierte productos multiperiodo en sumas y facilita el modelado estadístico, mientras que el retorno simple es exactamente lineal en la agregación de portafolios. Empíricamente, sus comportamientos básicos son muy similares.
* **El foco econométrico está en la distribución condicional:** Factorizar la distribución conjunta en el producto de distribuciones condicionales (Ecs. 1.15–1.16) establece la base tanto para modelar dependencias temporales como para la estimación por máxima verosimilitud (Ec. 1.18).
* **Los retornos financieros no son normales:** Presentan exceso de curtosis positivo (colas pesadas y picos más pronunciados alrededor de la media), agrupamiento de volatilidad y valores extremos pronunciados, especialmente en frecuencia diaria.
* **El universo financiero abarca múltiples procesos:** Además de los retornos accionarios, el análisis comprende la volatilidad condicional, los valores extremos, las tasas de interés, los rendimientos de bonos, los tipos de cambio y las ganancias corporativas, cada uno con propiedades estadísticas propias.

## 11. Glosario breve de términos importantes

* **Asimetría (*Skewness*):** Tercer momento central normalizado que mide el grado de asimetría de una distribución respecto a su media.
* **Capitalización continua (*Continuous Compounding*):** Proceso límite de acumulación de intereses con infinitos periodos de capitalización por año, descrito por la función exponencial.
* **Clústeres de volatilidad (*Volatility Clusters*):** Fenómeno empírico por el cual la variabilidad de los retornos varía en el tiempo agrupándose en periodos de alta y baja dispersión.
* **Cuantil $p$-ésimo (*$p$-th Quantile*):** Valor mínimo $x_p$ tal que la función de distribución acumulada cumple $F_X(x_p) \ge p$.
* **Curtosis y exceso de curtosis (*Kurtosis / Excess Kurtosis*):** Cuarto momento central normalizado $K(x)$ que mide el peso de las colas; su exceso respecto a la normal es $K(x) - 3$.
* **Distribución de Cauchy:** Distribución estable no normal, simétrica respecto a su mediana, con colas muy gruesas y varianza infinita.
* **Estimación por Máxima Verosimilitud (*MLE*):** Método para estimar el vector de parámetros $\theta$ maximizando la función de verosimilitud (o equivalentemente la log-verosimilitud) de los datos observados.
* **Leptocúrtica / Platicúrtica:** Distribución con exceso de curtosis positivo (colas pesadas) o negativo (colas cortas), respectivamente.
* **Mezcla de normales (*Scale / Finite Mixture of Normals*):** Distribución en la que los retornos son normales con varianza aleatoria (continua o discreta), capaz de generar colas pesadas con momentos finitos.
* **Posición larga / corta (*Long / Short Position*):** Tenencia directa de un activo frente a la venta de un activo tomado en préstamo con obligación de recompra futura.
* **Prueba de Jarque-Bera (*JB Test*):** Contraste conjunto de normalidad basado en la asimetría y el exceso de curtosis muestrales, con distribución asintótica $\chi_2^2$.
* **Retorno en exceso (*Excess Return*):** Diferencia entre el retorno de un activo y el de un activo de referencia (usualmente libre de riesgo).
* **Retorno logarítmico (*Log Return*):** Logaritmo natural del retorno simple bruto, $r_t = \ln(1 + R_t) = \ln(P_t) - \ln(P_{t-1})$.
* **Tamaño de *tick* (*Tick Size*):** Incremento mínimo discreto en el que puede variar el precio de una acción negociada en bolsa.

## 12. Preguntas de repaso

1. ¿Qué característica fundamental distingue al análisis de series temporales financieras de otras ramas del análisis de series temporales, y por qué hace indispensables a los métodos estadísticos?
2. Según Campbell, Lo y MacKinlay (1997), ¿cuáles son las dos razones principales para trabajar con retornos de activos en lugar de precios?
3. Demuestre cómo se relacionan el retorno simple $R_t$ y el retorno logarítmico $r_t$ (tanto en decimales como en porcentajes) y explique por qué $r_t$ tiene ventaja en la agregación temporal, mientras que $R_t$ la tiene en la agregación de portafolios.
4. ¿En qué consiste la aproximación de Taylor de primer orden para el retorno anualizado (Ec. 1.3) y qué precaución debe tenerse al emplearla?
5. Explique cómo se modifican las definiciones de retorno simple y logarítmico cuando un activo paga dividendos $D_t$, y qué obligaciones tiene un vendedor en corto respecto a dichos dividendos.
6. ¿Cómo se construyen las pruebas asintóticas individuales para la asimetría y el exceso de curtosis, y cómo los combina el estadístico de Jarque-Bera (1987)?
7. Explique la partición de la distribución conjunta de una serie univariada de retornos en distribuciones condicionales (Ecs. 1.15–1.16) y describa cómo se formula bajo este esquema la hipótesis de caminata aleatoria.
8. Compare las ventajas y desventajas de modelar la distribución marginal de los retornos mediante: (a) distribución normal, (b) distribución lognormal, (c) distribuciones estables no normales y (d) mezclas finitas o de escala de distribuciones normales.
9. A partir de la partición temporal, derive la función de log-verosimilitud para una serie de retornos condicionalmente normales $N(\mu_t, \sigma_t^2)$.
10. Resuma las seis observaciones empíricas derivadas de la Tabla 1.2 y explique qué revela la Figura 1.4 respecto al supuesto de normalidad en los retornos mensuales de IBM.
11. ¿Por qué el supuesto de continuidad de los retornos resulta problemático en datos de alta frecuencia (*tick-by-tick*)?
12. Según la Sección 1.3 y la Tabla 1.3, ¿cómo se comportan la media y la desviación estándar muestrales respecto al plazo al vencimiento en las tasas de interés del Tesoro en comparación con los retornos de portafolios de bonos?
13. *(Aplicación práctica basada en los Ejercicios 1.1–1.5)* Si cuenta con una serie de retornos simples diarios o mensuales de acciones, índices o tipos de cambio, ¿qué pasos seguiría para transformarlos en retornos logarítmicos porcentuales, calcular su retorno promedio anual y contrastar al $5\%$ de significancia si su media, su asimetría y su exceso de curtosis son iguales a cero?