# Build context is the repo root: the site reads ../evaluation and ../rules, so the same layout is kept.
FROM nginx:1.27-alpine
COPY companion/nginx.conf /etc/nginx/conf.d/default.conf
COPY companion /usr/share/nginx/html/companion
COPY evaluation /usr/share/nginx/html/evaluation
COPY rules /usr/share/nginx/html/rules
EXPOSE 80
