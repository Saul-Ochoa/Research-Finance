# Segundo Capítulo - Linear Time Series Analysis and Its Applications

> **Referencia base:** Ruey S. Tsay, *Analysis of Financial Time Series* (2.ª edición, 2005), Capítulo 2, pp. 24–96.

## 1. Título del capítulo

**Chapter 2: Linear Time Series Analysis and Its Applications**

## 2. Objetivo o idea principal del capítulo

El objetivo principal del capítulo es presentar los fundamentos teóricos del **análisis de series temporales lineales**, introducir los modelos econométricos lineales básicos para capturar la dependencia dinámica de una serie financiera y demostrar su aplicación práctica a retornos de activos, tasas de interés y variables macroeconómicas. La idea central es que una serie de retornos $\{r_t\}$ puede estudiarse como una colección de variables aleatorias indexadas en el tiempo cuya estructura lineal se caracteriza mediante la **estacionariedad** y la **función de autocorrelación (ACF)**; dominar estos modelos lineales constituye la base indispensable para comprender los modelos de volatilidad y no lineales de los capítulos posteriores.

## 3. Resumen general

El capítulo construye de forma progresiva el marco completo del análisis lineal univariado de series temporales financieras a lo largo de once secciones y un apéndice de comandos en SCA:

* **Secciones 2.1 a 2.3 (Fundamentos):** Establecen la noción de estacionariedad (estricta y débil), la función de autocorrelación (ACF), las pruebas de significancia individual y conjunta (Box–Pierce y Ljung–Box), y definen el ruido blanco y el proceso lineal general mediante los pesos $\psi$.
* **Secciones 2.4 a 2.6 (Modelos estacionarios AR, MA y ARMA):** Desarrollan en detalle los modelos autorregresivos ($\text{AR}(p)$), de medias móviles ($\text{MA}(q)$) y mixtos ($\text{ARMA}(p,q)$), cubriendo sus propiedades teóricas (estacionariedad, invertibilidad, raíces características y ciclos estocásticos), identificación de órdenes (ACF, PACF, EACF, AIC y BIC), estimación (mínimos cuadrados condicionales y máxima verosimilitud condicional y exacta), verificación diagnóstica, bondad de ajuste ($R^2$ y $R^2$ ajustado), pronóstico recursivo y reversión a la media.
* **Sección 2.7 (No estacionariedad por raíz unitaria):** Analiza series de precios, tasas de interés y tipos de cambio mediante modelos de caminata aleatoria (*random walk*), caminata aleatoria con deriva (*drift*), series estacionarias en tendencia, procesos $\text{ARIMA}(p,d,q)$, diferenciación y pruebas de raíz unitaria de Dickey–Fuller (DF) y Dickey–Fuller Aumentada (ADF).
* **Sección 2.8 (Modelos estacionales):** Introduce la diferenciación estacional, los modelos estacionales multiplicativos (en especial el *airline model*) y la distinción entre estacionalidad estocástica y determinística (variables *dummy* como el efecto enero).
* **Secciones 2.9 y 2.10 (Regresión con errores de series temporales y estimación consistente de covarianzas):** Aborda el problema de la correlación serial en los residuos de regresiones lineales (proponiendo estimación conjunta por máxima verosimilitud) y presenta los estimadores consistentes de la matriz de covarianzas ante heterocedasticidad (HC de White) y ante heterocedasticidad y autocorrelación (HAC de Newey–West).
* **Sección 2.11 (Modelos de memoria larga):** Introduce los procesos diferenciados fraccionalmente y los modelos $\text{ARFIMA}(p,d,q)$, cuya ACF decae a tasa polinómica en lugar de exponencial.

## 4. Conceptos clave y definiciones

* **Estacionariedad estricta:** Propiedad de una serie $\{r_t\}$ tal que la distribución conjunta de $(r_{t_1}, \dots, r_{t_k})$ es idéntica a la de $(r_{t_1+t}, \dots, r_{t_k+t})$ para todo desplazamiento temporal $t$. Es una condición muy fuerte y difícil de verificar empíricamente.
* **Estacionariedad débil:** Condición más operativa que exige que la media $E(r_t) = \mu$ sea constante y la autocovarianza $\text{Cov}(r_t, r_{t-l}) = \gamma_l$ dependa únicamente del rezago $l$ (asumiendo implícitamente que los dos primeros momentos son finitos). Si la serie es normal, estacionariedad débil y estricta son equivalentes.
* **Autocovarianza ($\gamma_l$) y Función de Autocorrelación ($\text{ACF}$, $\rho_l$):** Medidas de la dependencia lineal entre $r_t$ y su valor rezagado $r_{t-l}$. Bajo estacionariedad débil, $\gamma_0 = \text{Var}(r_t)$, $\gamma_{-l} = \gamma_l$, $\rho_0 = 1$, $\rho_l = \rho_{-l}$ y $-1 \le \rho_l \le 1$.
* **Ruido blanco (*white noise*):** Secuencia $\{r_t\}$ de variables aleatorias independientes e idénticamente distribuidas (iid) con media y varianza finitas (si es normal con media cero y varianza $\sigma^2$, se denomina *ruido blanco gaussiano*). Todas sus autocorrelaciones son cero.
* **Serie temporal lineal:** Proceso expresable como $r_t = \mu + \sum_{i=0}^\infty \psi_i a_{t-i}$, donde $\{a_t\}$ es ruido blanco de media cero (*innovación* o *shock* en $t$) y los coeficientes $\psi_i$ ($\psi_0 = 1$) son los **pesos $\psi$**.
* **Operador de rezago (*back-shift* o *lag operator*, $B$ o $L$):** Operador lineal definido por $B r_t = r_{t-1}$ (y $B^k r_t = r_{t-k}$).
* **Raíces características:** Inversos de las soluciones de la ecuación polinómica característica $1 - \phi_1 x - \dots - \phi_p x^p = 0$ de un modelo $\text{AR}(p)$ o $\text{ARMA}(p,q)$.
* **Función de Autocorrelación Parcial ($\text{PACF}$):** Contribución marginal de $r_{t-j}$ sobre $r_t$ una vez descontado el efecto lineal de los rezagos intermedios $r_{t-1}, \dots, r_{t-j+1}$; en un modelo $\text{AR}(p)$ se corta abruptamente después del rezago $p$.
* **Función de Autocorrelación Extendida ($\text{EACF}$):** Tabla bidimensional propuesta por Tsay y Tiao (1984) para identificar el orden $(p,q)$ de un proceso $\text{ARMA}(p,q)$ localizando el vértice superior izquierdo de un triángulo de ceros.
* **Invertibilidad:** Propiedad de un modelo $\text{MA}$ o $\text{ARMA}$ por la cual los pesos $\pi_i$ de su representación $\text{AR}(\infty)$ decaen a cero conforme aumenta el rezago, lo que exige que todos los ceros del polinomio $\theta(B)$ sean mayores que $1$ en módulo.
* **Reversión a la media (*mean reversion*):** Propiedad de toda serie estacionaria por la cual el pronóstico puntual a horizonte $l$ converge a la media incondicional $E(r_t)$ conforme $l \to \infty$.
* **No estacionariedad por raíz unitaria:** Caso en que el polinomio autorregresivo posee una raíz característica igual a $1$ (como la caminata aleatoria o los modelos $\text{ARIMA}$), generando varianza no acotada y memoria permanente ante los *shocks*.
* **Diferenciación (regular y estacional):** Transformación de una serie no estacionaria en estacionaria tomando cambios sucesivos: $\Delta y_t = (1-B)y_t$ (regular) y $\Delta_s y_t = (1-B^s)y_t$ (estacional con periodicidad $s$).
* **Serie de memoria larga (*long-memory*):** Proceso estacionario cuya ACF decae lentamente hacia cero a una tasa polinómica en vez de exponencial, y cuya densidad espectral diverge en frecuencia cero.

## 5. Características principales de las series temporales financieras

A partir de los análisis empíricos desarrollados en el capítulo, destacan las siguientes características de las series financieras bajo el enfoque lineal:

1. **Dependencia serial débil en acciones individuales frente a índices de mercado:** Los retornos mensuales de acciones individuales (como IBM o 3M) suelen comportarse de forma muy cercana al ruido blanco (sin autocorrelaciones significativas), mientras que los índices de mercado (CRSP *value-weighted* y *equal-weighted*) presentan autocorrelaciones seriales pequeñas pero estadísticamente significativas.
2. **Impacto acumulado de una media positiva pequeña:** Aunque el término constante estimado en retornos mensuales sea numéricamente pequeño (p. ej., $\hat{\mu} \approx 0.01$ en el índice CRSP *value-weighted*), implica un crecimiento compuesto sustancial a largo plazo ($10.53\%$ anual entre 1926 y 1997, transformando $\$1$ en $\$1350$).
3. **Raíz unitaria en log-precios y tasas de interés:** Los log-precios de activos e índices (como el S&P 500 o 3M) y las tasas de interés exhiben no estacionariedad de raíz unitaria (con ACF muestral cercana a $1$ y decaimiento muy lento), mientras que sus primeras diferencias (retornos o cambios en tasas) suelen ser estacionarias.
4. **Estacionalidad en utilidades corporativas y efectos calendario:** Series como las ganancias trimestrales por acción (Johnson & Johnson) muestran crecimiento exponencial, variabilidad creciente y fuerte periodicidad ($s=4$); ciertos índices de acciones pequeñas (CRSP Decil 1) exhiben estacionalidad determinística asociada al **efecto enero**.
5. **Correlación serial y heterocedasticidad en regresiones financieras:** Al regresar series financieras relacionadas (como tasas del Tesoro a 1 y 3 años), los residuos suelen ser no estacionarios en niveles (indicando ausencia de cointegración en el periodo, coherente con episodios de curva de rendimientos invertida) y presentan correlación serial y heterocedasticidad en diferencias, lo que invalida los errores estándar clásicos de MCO.
6. **Memoria larga en retornos absolutos:** Aunque los retornos simples o logarítmicos tengan poca o nula autocorrelación, los **retornos absolutos** diarios de índices de mercado (CRSP VW y EW) exhiben autocorrelaciones muestrales moderadas que permanecen significativas incluso más allá del rezago 300.

## 6. Explicación de conceptos técnicos relevantes y fórmulas

### 6.1. Autocorrelación y pruebas Portmanteau

* **Autocorrelación teórica (Ec. 2.1) y muestral (Ec. 2.2) de rezago $l$:**
  

  $$
  \rho_l = \frac{\text{Cov}(r_t, r_{t-l})}{\text{Var}(r_t)} = \frac{\gamma_l}{\gamma_0}, \qquad \hat{\rho}_l = \frac{\sum_{t=l+1}^{T}(r_t - \bar{r})(r_{t-l} - \bar{r})}{\sum_{t=1}^{T}(r_t - \bar{r})^2}, \quad 0 \le l < T - 1
  $$

* **Prueba individual de ACF (con fórmula de Bartlett):** Para contrastar $H_0: \rho_l = 0$ frente a $H_a: \rho_l \ne 0$:
  

  $$
  t\text{-ratio} = \frac{\hat{\rho}_l}{\sqrt{\left(1 + 2\sum_{i=1}^{l-1}\hat{\rho}_i^2\right)/T}} \stackrel{a}{\sim} N(0,1)
  $$

* **Pruebas conjuntas (Portmanteau) de Box–Pierce y Ljung–Box (Ec. 2.3):** Para contrastar $H_0: \rho_1 = \dots = \rho_m = 0$:
  

  $$
  Q^*(m) = T \sum_{l=1}^{m} \hat{\rho}_l^2, \qquad Q(m) = T(T+2) \sum_{l=1}^{m} \frac{\hat{\rho}_l^2}{T - l} \stackrel{a}{\sim} \chi_m^2
  $$

  
  Se recomienda elegir $m \approx \ln(T)$ (salvo en series estacionales). En residuos de modelos estimados, los grados de libertad se ajustan a $m - g$, donde $g$ es el número de coeficientes $\text{AR}$ y $\text{MA}$ estimados.

### 6.2. Serie lineal general y modelos $\text{AR}(p)$

* **Representación lineal (Ec. 2.4) y momentos (Ecs. 2.5–2.7):**
  

  $$
  r_t = \mu + \sum_{i=0}^{\infty} \psi_i a_{t-i} \quad (\psi_0 = 1)
  $$

  $$
  E(r_t) = \mu, \qquad \text{Var}(r_t) = \sigma_a^2 \sum_{i=0}^{\infty} \psi_i^2, \qquad \gamma_l = \sigma_a^2 \sum_{j=0}^{\infty} \psi_j \psi_{j+l}, \qquad \rho_l = \frac{\sum_{i=0}^{\infty} \psi_i \psi_{i+l}}{1 + \sum_{i=1}^{\infty} \psi_i^2}
  $$

* **Modelo $\text{AR}(1)$ (Ec. 2.8) y propiedades bajo estacionariedad ($\vert\phi_1\vert < 1$):**
  

  $$
  r_t = \phi_0 + \phi_1 r_{t-1} + a_t, \qquad \mu = \frac{\phi_0}{1 - \phi_1}, \qquad \text{Var}(r_t) = \frac{\sigma_a^2}{1 - \phi_1^2}, \qquad \rho_l = \phi_1^l
  $$

* **Modelo $\text{AR}(2)$ (Ec. 2.12), ecuación de momentos (Ec. 2.13) y ciclos estocásticos:**
  

  $$
  r_t = \phi_0 + \phi_1 r_{t-1} + \phi_2 r_{t-2} + a_t, \qquad (1 - \phi_1 B - \phi_2 B^2)\rho_l = 0 \quad (l > 0)
  $$

  
  Si $\phi_1^2 + 4\phi_2 < 0$, las raíces características son complejas conjugadas ($a \pm bi$) y la ACF exhibe ondas sinusoidales amortiguadas con longitud promedio de ciclo:
  

  $$
  k = \frac{2\pi}{\cos^{-1}\!\left[\phi_1 / (2\sqrt{-\phi_2})\right]} = \frac{2\pi}{\cos^{-1}\!\left(a / \sqrt{a^2 + b^2}\right)}
  $$

* **Modelo $\text{AR}(p)$ general (Ec. 2.9):**
  

  $$
  r_t = \phi_0 + \phi_1 r_{t-1} + \dots + \phi_p r_{t-p} + a_t, \qquad E(r_t) = \frac{\phi_0}{1 - \phi_1 - \dots - \phi_p}
  $$

  
  Es débilmente estacionario si y solo si todas las raíces características son menores que $1$ en módulo.

* **Criterios de información (Ec. 2.16) y bondad de ajuste:** Para un $\text{AR}(l)$ gaussiano con estimador MLE $\tilde{\sigma}_l^2$:
  

  $$
  \text{AIC}(l) = \ln(\tilde{\sigma}_l^2) + \frac{2l}{T}, \qquad \text{BIC}(l) = \ln(\tilde{\sigma}_l^2) + \frac{l \ln(T)}{T}
  $$

  $$
  R^2 = 1 - \frac{\sum_{t=p+1}^{T} \hat{a}_t^2}{\sum_{t=p+1}^{T} (r_t - \bar{r})^2}, \qquad \text{Adj-}R^2 = 1 - \frac{\hat{\sigma}_a^2}{\hat{\sigma}_r^2}
  $$

* **Pronóstico en $\text{AR}(p)$:** Bajo pérdida cuadrática mínima desde el origen $h$, el pronóstico a $l$ pasos es $\hat{r}_h(l) = \phi_0 + \sum_{i=1}^p \phi_i \hat{r}_h(l-i)$ (con $\hat{r}_h(i) = r_{h+i}$ si $i \le 0$). La varianza del error a 1 paso es $\sigma_a^2$ y a 2 pasos es $(1 + \phi_1^2)\sigma_a^2$. Para un $\text{AR}(1)$, la vida media (*half-life*) de reversión a la media se expresa en el texto como $k = \ln(0.5 / \vert\phi_1\vert)$.

### 6.3. Modelos $\text{MA}(q)$ y $\text{ARMA}(p,q)$

* **Modelo $\text{MA}(q)$ (Ec. 2.22):**
  

  $$
  r_t = c_0 + a_t - \theta_1 a_{t-1} - \dots - \theta_q a_{t-q} = c_0 + (1 - \theta_1 B - \dots - \theta_q B^q)a_t
  $$

  
  Siempre es débilmente estacionario con $E(r_t) = c_0$ y $\text{Var}(r_t) = (1 + \theta_1^2 + \dots + \theta_q^2)\sigma_a^2$. Para $\text{MA}(1)$, $\rho_1 = -\theta_1/(1 + \theta_1^2)$ y $\rho_l = 0$ para $l > 1$; es invertible si $\vert\theta_1\vert < 1$. Los pronósticos alcanzan $c_0$ después de $q$ pasos.

* **Modelo $\text{ARMA}(p,q)$ (Ec. 2.28) y sus tres representaciones (Ecs. 2.29–2.34):**
  

  $$
  (1 - \phi_1 B - \dots - \phi_p B^p)r_t = \phi_0 + (1 - \theta_1 B - \dots - \theta_q B^q)a_t
  $$

  * *Representación $\text{AR}(\infty)$* ($\pi(B) = \phi(B)/\theta(B)$, Ec. 2.31):
    

    $$
    r_t = \frac{\phi_0}{1 - \theta_1 - \dots - \theta_q} + \sum_{i=1}^{\infty} \pi_i r_{t-i} + a_t
    $$

  * *Representación $\text{MA}(\infty)$* ($\psi(B) = \theta(B)/\phi(B)$, Ec. 2.32, función de impulso-respuesta) y varianza del error de pronóstico a $l$ pasos (Ec. 2.34):
    

    $$
    r_t = \mu + a_t + \sum_{i=1}^{\infty} \psi_i a_{t-i}, \qquad \text{Var}[e_h(l)] = \left(1 + \psi_1^2 + \dots + \psi_{l-1}^2\right)\sigma_a^2
    $$

### 6.4. Raíz unitaria, modelos estacionales, regresión HAC y memoria larga

* **Caminata aleatoria (Ec. 2.35) y caminata aleatoria con deriva (Ec. 2.36):**
  

  $$
  p_t = p_{t-1} + a_t \quad (\hat{p}_h(l) = p_h,\; \text{Var}[e_h(l)] = l\sigma_a^2)
  $$

  $$
  p_t = \mu + p_{t-1} + a_t \implies p_t = t\mu + p_0 + \sum_{i=1}^{t} a_i
  $$

* **Pruebas de raíz unitaria DF (Ecs. 2.38–2.39) y ADF (Ec. 2.40):** Para contrastar $H_0: \beta = 1$ (o $\beta_c = \beta - 1 = 0$) frente a $H_a: \beta < 1$:
  

  $$
  x_t = c_t + \beta x_{t-1} + \sum_{i=1}^{p-1} \phi_i \Delta x_{t-i} + e_t, \qquad \text{ADF-test} = \frac{\hat{\beta} - 1}{\text{std}(\hat{\beta})}
  $$

* **Modelo estacional multiplicativo (*airline model*, Ec. 2.41):**
  

  $$
  (1 - B^s)(1 - B)x_t = (1 - \theta B)(1 - \Theta B^s)a_t, \qquad \vert\theta\vert < 1,\; \vert\Theta\vert < 1
  $$

  
  Para $w_t = (1 - B^s)(1 - B)x_t$, sus únicas autocorrelaciones no nulas ($l > 0$) son $\rho_1 = -\theta/(1+\theta^2)$, $\rho_s = -\Theta/(1+\Theta^2)$ y $\rho_{s-1} = \rho_{s+1} = \rho_1 \rho_s$.

* **Regresión con errores de series temporales (Ec. 2.43) y estimadores HC / HAC (Ecs. 2.49–2.50):** Para $y_t = x_t'\beta + e_t$:
  

  $$
  \text{Cov}(\hat{\beta})_{\text{HC}} = \left(\sum_{t=1}^{T} x_t x_t'\right)^{-1} \left(\frac{T}{T-k}\sum_{t=1}^{T} \hat{e}_t^2 x_t x_t'\right) \left(\sum_{t=1}^{T} x_t x_t'\right)^{-1}
  $$

  $$
  \text{Cov}(\hat{\beta})_{\text{HAC}} = \left(\sum_{t=1}^{T} x_t x_t'\right)^{-1} \hat{C}_{\text{HAC}} \left(\sum_{t=1}^{T} x_t x_t'\right)^{-1}
  $$

  
  donde $\hat{C}_{\text{HAC}} = \sum_{t=1}^{T}\hat{e}_t^2 x_t x_t' + \sum_{j=1}^{l} w_j \sum_{t=j+1}^{T}(x_t \hat{e}_t \hat{e}_{t-j} x_{t-j}' + x_{t-j}\hat{e}_{t-j}\hat{e}_t x_t')$, con pesos de Bartlett $w_j = 1 - j/(l+1)$ y $l = \lfloor 4(T/100)^{2/9} \rfloor$.

* **Proceso diferenciado fraccionalmente (Ec. 2.51) y densidad espectral (Ec. 2.52):**
  

  $$
  (1 - B)^d x_t = a_t, \qquad -0.5 < d < 0.5
  $$

  $$
  \rho_k \approx \frac{(-d)!}{(d-1)!}\,k^{2d-1} \;\; (k \to \infty), \qquad f(\omega) \sim \omega^{-2d} \;\; (\omega \to 0)
  $$

  
  Si $(1-B)^d x_t$ sigue un $\text{ARMA}(p,q)$, entonces $x_t$ es un proceso $\text{ARFIMA}(p,d,q)$.

## 7. Ejemplos o casos mencionados en el texto

### Ejemplos y estudios de caso

* **Retornos mensuales de IBM vs. Índice CRSP *Value-Weighted* (1926–1997, $T=864$):** En IBM (Fig. 2.1), la ACF está dentro de las bandas de dos errores estándar y Ljung–Box confirma ausencia de correlación serial ($Q(5)=5.4, p=0.37$; $Q(10)=14.1, p=0.17$ en simples). En el índice VW (Fig. 2.2), existe correlación serial significativa ($Q(5)=27.8, Q(10)=36.0, p < 0.0003$). Se identifica y refina un modelo $\text{AR}(3)$ sin rezago 2 ($r_t = 0.0102 + 0.103 r_{t-1} - 0.122 r_{t-3} + a_t$, $\hat{\sigma}_a = 0.0542$, $Q(12)=17.2, p=0.070$), y se muestran sus pronósticos de 1 a 6 pasos (Tabla 2.2) y los de un $\text{AR}(5)$ para retornos logarítmicos (Fig. 2.7).
* **Ejemplo 2.1 (Tasa de crecimiento del PNB real trimestral de EE. UU., 1947.II–1991.I):** Se ajusta un $\text{AR}(3)$ (Ec. 2.15, Fig. 2.5 y PACF en Fig. 2.6) cuyo polinomio se factoriza en $(1+0.52B)(1-0.87B+0.27B^2)=0$. El factor cuadrático tiene raíces complejas ($\phi_1^2 + 4\phi_2 = -0.3231 < 0$), confirmando ciclos económicos estocásticos con duración media $k \approx 10.83$ trimestres ($\approx 3$ años).
* **Índice CRSP *Equal-Weighted* mensual (1926–2003):** La ACF (Fig. 2.8) sugiere un $\text{MA}(9)$ restringido a los rezagos 1, 3 y 9. Se comparan MLE condicional (Ec. 2.23) y exacto (Ec. 2.24), obteniendo resultados casi idénticos, y se evalúan pronósticos a 10 pasos (Tabla 2.3), verificando que al paso 10 el pronóstico converge exactamente a la media muestral ($0.0126$).
* **Retornos logarítmicos mensuales de 3M (1946–1997, $T=623$):** La ACF (Fig. 2.9) y la EACF (Tabla 2.5) identifican un $\text{ARMA}(0,0)$ (ruido blanco con media positiva $0.0115$, Ec. 2.37). Al reconstruir los log-precios con y sin deriva (Fig. 2.10), se evidencia cómo la constante $0.0115$ genera la pendiente ascendente de largo plazo.
* **Ejemplo 2.2 (Pruebas ADF en PIB de EE. UU. y S&P 500):** Para el log-PIB trimestral (1947.I–2003.IV, Fig. 2.11) con $p=10$, $\text{ADF} = -1.131$ ($p=0.7038$); para el log-índice S&P 500 diario (1990–2003, $T=3532$, Fig. 2.12) con $p=14$, $\text{ADF} = -0.9648$ ($p=0.9469$). En ambos casos no se rechaza la raíz unitaria.
* **Ejemplo 2.3 (Ganancias trimestrales por acción de Johnson & Johnson, 1960–1980):** Tras aplicar logaritmos (Fig. 2.13) y diferenciación regular y estacional (Fig. 2.14), se ajusta el *airline model* $(1-B)(1-B^4)x_t = (1-0.678B)(1-0.314B^4)a_t$ ($\hat{\sigma}_a = 0.089$, $Q(12)=10.0, p=0.44$) y se pronostican 8 trimestres fuera de muestra (Fig. 2.15).
* **Ejemplo 2.4 (Efecto enero en CRSP Decil 1, 1960–2003, $T=528$):** La ACF (Fig. 2.16) muestra picos en rezagos 12, 24 y 36. La estimación por MLE exacto revela cancelación entre los factores estacionales AR y MA ($0.996$ vs. $0.999$), indicando estacionalidad determinística que se elimina por completo mediante una regresión con variable *dummy* para enero.
* **Tasas semanales del Tesoro de EE. UU. a 1 y 3 años (1962–1999, $T=1967$):** La regresión en niveles (Ec. 2.44, Figs. 2.17–2.19) arroja un engañoso $R^2=95.8\%$ con residuos no estacionarios. Al diferenciar ambas series (Ec. 2.45, Figs. 2.20–2.21) y añadir un error $\text{MA}(1)$ (Ec. 2.47), se obtiene un modelo adecuado. Al aplicar estimadores HC y HAC sobre la regresión en diferencias, el $t$-ratio de $c_{1t}$ cae de $104.63$ (MCO) a $46.73$ (HC) y $40.08$ (HAC).
* **Memoria larga en retornos absolutos diarios (CRSP VW y EW, 1962–1997):** La Fig. 2.22 muestra que la ACF de los retornos absolutos decae muy lentamente, manteniéndose significativa al $5\%$ después de 300 rezagos.

### Descripción y relevancia de tablas y figuras principales

* **Figuras 2.1 y 2.2:** ACF muestral de retornos de IBM y del índice CRSP VW; contrastan un proceso cercano a ruido blanco frente a un índice con dependencia serial.
* **Figuras 2.3 y 2.4:** ACF teóricas de modelos $\text{AR}(1)$ y $\text{AR}(2)$; ilustran el decaimiento exponencial, alternante y las ondas amortiguadas por raíces complejas.
* **Tablas 2.1 y 2.2 / Figuras 2.5, 2.6 y 2.7:** Identificación (PACF y AIC) y pronósticos fuera de muestra de modelos AR aplicados al índice CRSP VW y al PNB real.
* **Tabla 2.3 / Figura 2.8:** Identificación por ACF y convergencia rápida de pronósticos en un modelo $\text{MA}(9)$ para el índice CRSP EW.
* **Tablas 2.4 y 2.5 / Figura 2.9:** Patrón triangular teórico y muestral de la EACF para identificar modelos $\text{ARMA}(p,q)$.
* **Figuras 2.10, 2.11 y 2.12:** Efecto de la deriva en log-precios (3M) y diagnóstico visual de raíz unitaria en PIB y S&P 500.
* **Figuras 2.13 a 2.16:** Transformación logarítmica, diferenciación estacional, pronóstico del *airline model* (J&J) y remoción del efecto enero (Decil 1).
* **Figuras 2.17 a 2.21:** Evolución, dispersión y diagnóstico de residuos en regresiones de tasas de interés en niveles y en diferencias.
* **Figura 2.22:** Evidencia empírica de memoria larga en retornos absolutos diarios.

## 8. Tablas comparativas o esquemas de síntesis

### 8.1. Comparación de modelos lineales estacionarios ($\text{AR}$, $\text{MA}$, $\text{ARMA}$)

| Característica | $\text{AR}(p)$ | $\text{MA}(q)$ | $\text{ARMA}(p,q)$ |
| :--- | :--- | :--- | :--- |
| **Estacionariedad débil** | Raíces características $< 1$ en módulo | Siempre estacionario | Raíces del polinomio $\text{AR}$ $< 1$ en módulo |
| **Invertibilidad** | Siempre invertible | Ceros de $\theta(B)$ $> 1$ en módulo | Ceros de $\theta(B)$ $> 1$ en módulo |
| **Comportamiento de la ACF** | Decaimiento exponencial y/o ondas amortiguadas | Se corta en el rezago $q$ ($\rho_l = 0$ si $l > q$) | Decaimiento tras los primeros rezagos (no se corta) |
| **Comportamiento de la PACF** | Se corta en el rezago $p$ ($\phi_{l,l} = 0$ si $l > p$) | Decaimiento exponencial / amortiguado | No se corta en ningún rezago finito |
| **Herramienta de identificación** | PACF, AIC, BIC | ACF | EACF (triángulo de ceros), AIC, BIC |
| **Significado de la constante** | $\mu = \phi_0 / (1 - \phi_1 - \dots - \phi_p)$ | $\mu = c_0$ | $\mu = \phi_0 / (1 - \phi_1 - \dots - \phi_p)$ |
| **Pronóstico a largo plazo** | Converge gradualmente a $\mu$ | Alcanza $\mu$ exactamente tras $q$ pasos | Converge a $\mu$ tras ajustar efectos MA iniciales |

### 8.2. Comparación entre procesos con tendencia y memoria

| Proceso | Ecuación básica | Media $E(p_t)$ | Varianza $\text{Var}(p_t)$ | Efecto de un *shock* $a_{t-i}$ | Comportamiento de la ACF |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Estacionario $\text{ARMA}$** | $\phi(B)r_t = \phi_0 + \theta(B)a_t$ | Constante $\mu$ | Finita y constante | Transitorio ($\psi_i \to 0$ exponencial) | Decae exponencialmente a $0$ |
| **Estacionario en tendencia** | $p_t = \beta_0 + \beta_1 t + r_t$ | $\beta_0 + \beta_1 t$ | Finita y constante ($\text{Var}(r_t)$) | Transitorio | Decae tras remover la tendencia lineal |
| **Caminata aleatoria con deriva** | $p_t = \mu + p_{t-1} + a_t$ | $p_0 + \mu t$ | Crece linealmente ($t\sigma_a^2$) | Permanente ($\psi_i = 1$) | Muestra $\hat{\rho}_l \to 1$ para todo $l$ fijo |
| **Memoria larga ($\text{ARFIMA}$)** | $(1-B)^d x_t = a_t$ ($0 < d < 0.5$) | Constante | Finita y constante | Decae muy lentamente | Decae a tasa polinómica ($k^{2d-1}$) |

## 9. Limitaciones, supuestos o advertencias importantes

* **Sesgo en muestras finitas de la ACF:** $\hat{\rho}_l$ es sesgado en orden $O(1/T)$, lo que puede ser importante si $T$ es pequeño (aunque suele ser menor en muestras financieras grandes).
* **Dependencia del parámetro $m$ en Ljung–Box:** La potencia de $Q(m)$ depende de $m$; en series estacionales no basta con $m \approx \ln(T)$ y deben incluirse múltiplos de la periodicidad $s$.
* **Invalidez de $R^2$ en series no estacionarias:** En un ajuste $\text{AR}(1)$ sobre una serie con raíz unitaria, $R^2 \to 1$ cuando $T \to \infty$ sin importar cuál sea el verdadero modelo subyacente. Además, $\text{Adj-}R^2$ ya no está acotado entre $0$ y $1$.
* **Pronósticos condicionales:** Al sustituir parámetros teóricos por estimados, se ignoran las incertidumbres de estimación (aunque la diferencia es pequeña si $T$ es grande).
* **Discrepancias en la selección de orden:** La PACF, el AIC y el BIC pueden sugerir órdenes distintos (BIC penaliza más con $\ln(T)$ y tiende a elegir modelos más parsimoniosos que AIC); la simplicidad y el conocimiento del problema son decisivos.
* **Diferencia entre MLE condicional y exacto:** En modelos $\text{MA}$ o estacionales cercanos a la no invertibilidad (o con muestras pequeñas), el MLE exacto es claramente preferible al condicional.
* **Riesgo de sobrediferenciación y mal uso de regresiones:** Ignorar la correlación serial en los residuos de una regresión lineal puede generar estimadores inconsistentes y $R^2$ engañosos. Se recomienda usar Ljung–Box en lugar de Durbin–Watson ($DW \approx 2(1-\hat{\rho}_1)$), ya que este último solo detecta correlación de rezago 1.
* **Distribuciones no estándar en pruebas DF/ADF:** Bajo raíz unitaria, el estadístico $t$ no sigue una distribución normal estándar sino una función del movimiento browniano estándar, requiriendo valores críticos simulados.
* **Alcance de los modelos lineales:** No todas las series temporales financieras son lineales; la presencia de no linealidad y heterocedasticidad condicional motiva los Capítulos 3 y 4.

## 10. Conclusiones o ideas clave para recordar

* **La estacionariedad débil es la base del análisis lineal:** Permite hacer inferencia y pronósticos consistentes apoyándose en la ACF y la PACF.
* **Cada clase de modelo deja una huella diagnóstica clara:** La PACF identifica modelos $\text{AR}(p)$, la ACF identifica modelos $\text{MA}(q)$ y la EACF identifica modelos $\text{ARMA}(p,q)$.
* **El significado de la constante depende de la estructura dinámica:** Es la media en un $\text{MA}$, está escalada por $1/(1-\sum\phi_i)$ en un $\text{AR}/\text{ARMA}$ estacionario, y se convierte en la pendiente temporal (*drift*) en una caminata aleatoria.
* **La diferenciación y las pruebas ADF son esenciales en precios y tasas:** Permiten distinguir entre procesos estacionarios, estacionarios en tendencia y no estacionarios por raíz unitaria, evitando regresiones espurias.
* **En presencia de heterocedasticidad y autocorrelación, la inferencia clásica falla:** Es imprescindible modelar explícitamente la dinámica de los errores (regresión con errores ARMA) o emplear estimadores consistentes de la matriz de covarianzas (White HC y Newey–West HAC).
* **Los modelos $\text{ARMA}$ son el puente hacia la volatilidad:** Aunque los retornos rara vez requieren modelos $\text{ARMA}$ complejos, su estructura matemática es fundamental porque los modelos $\text{GARCH}$ equivalen a representaciones $\text{ARMA}$ para los residuos al cuadrado $a_t^2$.

## 11. Glosario breve de términos importantes

* **ACF / PACF / EACF:** Funciones de autocorrelación, autocorrelación parcial y autocorrelación extendida utilizadas para diagnosticar dependencia lineal e identificar órdenes de modelos.
* **AIC / BIC:** Criterios de información de Akaike y Bayesiano (Schwarz) basados en la verosimilitud que equilibran bondad de ajuste y parsimonia.
* **Airline Model:** Modelo estacional multiplicativo $(1-B^s)(1-B)x_t = (1-\theta B)(1-\Theta B^s)a_t$ de amplia aplicación en series estacionales.
* **ARFIMA($p,d,q$):** Modelo autorregresivo fraccionalmente integrado de medias móviles que captura memoria larga con $-0.5 < d < 0.5$.
* **Caminata aleatoria (*Random Walk*):** Proceso de raíz unitaria $p_t = p_{t-1} + a_t$ no predecible y sin reversión a la media; con constante $\mu$ se denomina *random walk with drift*.
* **Estadístico de Ljung–Box ($Q(m)$):** Prueba Portmanteau para contrastar conjuntamente si las primeras $m$ autocorrelaciones son cero.
* **Estimadores HC y HAC:** Estimadores consistentes de la matriz de covarianzas de MCO ante heterocedasticidad (White, 1980) y ante heterocedasticidad y autocorrelación (Newey–West, 1987).
* **Función de impulso-respuesta:** Secuencia de pesos $\psi_i$ en la representación $\text{MA}(\infty)$ que mide el impacto de un *shock* pasado $a_{t-i}$ sobre $r_t$.
* **Invertibilidad:** Condición bajo la cual los pesos $\pi_i$ de la representación $\text{AR}(\infty)$ convergen a cero.
* **Operador de rezago ($B$ o $L$):** Operador algebraico que desplaza una serie un periodo hacia atrás ($B r_t = r_{t-1}$).
* **Prueba ADF:** Prueba de Dickey–Fuller Aumentada para contrastar la presencia de raíz unitaria en procesos $\text{AR}(p)$.
* **Reversión a la media:** Convergencia de los pronósticos multipaso de una serie estacionaria hacia su media incondicional.
* **Ruido blanco:** Secuencia de variables aleatorias iid con media y varianza finitas y autocorrelaciones nulas.

## 12. Preguntas de repaso

1. ¿Cuál es la diferencia entre estacionariedad estricta y estacionariedad débil, y bajo qué supuesto ambas resultan equivalentes?
2. Explique cómo se construye el estadístico de Ljung–Box $Q(m)$, cómo se ajustan sus grados de libertad cuando se aplica a los residuos de un modelo $\text{ARMA}(p,q)$ y por qué se prefiere sobre el estadístico de Durbin–Watson.
3. ¿Qué diferencia empírica muestran las Figuras 2.1 y 2.2 entre los retornos mensuales de IBM y los del índice CRSP *value-weighted*, y qué implicación tiene esto respecto a la hipótesis de eficiencia de mercado?
4. Derive la condición de estacionariedad débil, la media, la varianza y la ACF de un modelo $\text{AR}(1)$. ¿Cómo cambia el patrón de la ACF cuando $\phi_1 > 0$ frente a $\phi_1 < 0$?
5. En un modelo $\text{AR}(2)$, ¿qué condición sobre $\phi_1$ y $\phi_2$ produce raíces características complejas y cómo se calcula la longitud promedio de los ciclos estocásticos resultantes?
6. Explique cómo se utilizan la PACF, el AIC y el BIC para seleccionar el orden $p$ de un modelo $\text{AR}(p)$ y por qué el BIC tiende a elegir modelos de menor orden que el AIC en muestras grandes.
7. ¿Por qué un modelo $\text{MA}(q)$ es siempre débilmente estacionario, qué significa que sea invertible y cómo se comportan sus pronósticos multipaso a partir del horizonte $l > q$?
8. Describa las tres representaciones de un modelo $\text{ARMA}(p,q)$ estacionario e invertible y explique cómo la representación $\text{MA}(\infty)$ demuestra la propiedad de reversión a la media.
9. Compare un proceso de caminata aleatoria con deriva frente a una serie estacionaria en tendencia en términos de su media, su varianza y el efecto de los *shocks* pasados.
10. ¿En qué consiste la prueba de Dickey–Fuller Aumentada (ADF) y por qué no pueden utilizarse los valores críticos de la distribución normal estándar para evaluar su estadístico?
11. Explique la estructura del *airline model* (Ec. 2.41), sus autocorrelaciones no nulas y cómo el Ejemplo 2.4 utiliza la estimación por máxima verosimilitud exacta para identificar estacionalidad determinística (efecto enero).
12. Describa el procedimiento de tres pasos para construir un modelo de regresión lineal con errores de series temporales y explique en qué casos es preferible utilizar los estimadores de White (HC) o Newey–West (HAC).
13. ¿Qué diferencia a un proceso de memoria larga ($\text{ARFIMA}$) de un proceso $\text{ARMA}$ estacionario y de un proceso con raíz unitaria en términos de su ACF y su densidad espectral?