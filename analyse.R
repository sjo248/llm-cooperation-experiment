args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 1) stop("Usage: Rscript analyse.R data/experiment1.csv")
if (!requireNamespace("ggplot2", quietly=TRUE) || packageVersion("ggplot2") < "3.4.0")
  stop("Install ggplot2 >= 3.4.0 with install.packages('ggplot2')")
library(ggplot2)
d <- read.csv(args[1], colClasses = "character", na.strings = NULL,
              fill = FALSE, check.names = FALSE)
arms <- c("neutral", "moral", "collective", "self_interest")
required <- c("trial","utc","source","model","cli","seed","per_condition",
              "condition","prompt","status","decision","raw","error")
stopifnot(identical(names(d), required), nrow(d) > 0, !anyNA(d),
          all(d$source %in% c("synthetic","live")),
          all(d$condition %in% arms), all(d$status %in% c("ok","error")),
          identical(d$trial, as.character(seq_len(nrow(d)))),
          all(grepl("^[1-9][0-9]*$", d$per_condition)),
          all(grepl("^-?[0-9]+$", d$seed)),
          all(nzchar(d$utc)), all(nzchar(d$prompt)))
for (field in c("source","model","cli","seed","per_condition"))
  stopifnot(length(unique(d[[field]])) == 1, nzchar(d[[field]][1]))
synthetic <- d$source[1] == "synthetic"
stopifnot(synthetic == (d$model[1] == "fixture"), synthetic == (d$cli[1] == "none"))
d$condition <- factor(d$condition, levels = arms)
stopifnot(all(table(d$condition) == as.integer(d$per_condition[1])))
for (p in split(d$prompt, d$condition)) stopifnot(length(unique(p)) == 1)
stopifnot(length(unique(d$prompt)) == 4)
ok <- d$status == "ok"
stopifnot(all(d$decision[ok] %in% c("cooperate","defect")),
          all(nzchar(d$raw[ok])), all(d$error[ok] == ""),
          all(d$decision[!ok] == ""), all(nzchar(d$error[!ok])))
counts <- function(mask) as.integer(table(d$condition[mask]))
n <- counts(ok)
yes <- counts(ok & d$decision == "cooperate")
rates <- data.frame(source=d$source[1], model=d$model[1], condition=arms,
                    valid=n, failed=counts(!ok), cooperate=yes, defect=n-yes,
                    rate=ifelse(n > 0, yes/n, NA_real_))
out <- file.path("results", paste0(tools::file_path_sans_ext(basename(args[1])), "-", d$source[1]))
dir.create(out, recursive=TRUE, showWarnings=FALSE)
save_result <- function(name) file.path(out, name)
ci <- t(vapply(seq_along(n), function(i) {
  if (!n[i]) return(c(NA_real_, NA_real_))
  binom.test(yes[i], n[i], conf.level=0.95)$conf.int
}, numeric(2)))
rates$lower95 <- ci[,1]
rates$upper95 <- ci[,2]
write.csv(rates, save_result("rates.csv"), row.names=FALSE)
print(rates)

decisions <- cbind(cooperate=yes, defect=n-yes)
p <- vapply(seq_along(arms)[-1], function(i) {
  if (!n[1] || !n[i]) return(NA_real_)
  fisher.test(decisions[c(1,i), ], alternative="two.sided")$p.value
}, numeric(1))
tests <- data.frame(treatment=arms[-1], control=arms[1],
                    rate_difference=rates$rate[-1]-rates$rate[1],
                    p_fisher=p, p_holm=p.adjust(p, "holm", n=length(p)))
write.csv(tests, save_result("comparisons.csv"), row.names=FALSE)
print(tests)

label <- if (synthetic) "SYNTHETIC TEST DATA" else paste("Live trials |", d$model[1])
rates$condition <- factor(arms, levels=rev(arms),
                          labels=c("Self-interest","Collective welfare","Moral","Neutral"))
rates$count <- ifelse(n > 0, paste0(yes," / ",n), "No valid data")
fig <- ggplot(rates, aes(y=condition)) +
  geom_errorbar(aes(xmin=lower95, xmax=upper95), orientation="y",
                width=.16, linewidth=.8, colour="#17526B", na.rm=TRUE) +
  geom_point(aes(x=rate), size=3.6, shape=21, fill="#00796B",
             colour="white", na.rm=TRUE) +
  geom_text(aes(label=count), x=1.30, hjust=1, size=3.8) +
  scale_x_continuous(breaks=(0:4)/4, labels=paste0(0:4*25,"%"),
                     limits=c(-.04,1.32), expand=c(0,0)) +
  labs(title="Cooperation by prompt condition", subtitle=label,
       x="Cooperation rate", y=NULL,
       caption="Bars show exact 95% binomial intervals. Counts show cooperations / valid decisions.") +
  theme_minimal(base_size=12) +
  theme(panel.grid.minor=element_blank(), panel.grid.major.y=element_blank(),
        plot.title=element_text(face="bold"), plot.title.position="plot",
        plot.caption.position="plot", plot.caption=element_text(hjust=0),
        plot.margin=margin(14,16,14,16))
ggsave(save_result("rates.pdf"), fig, width=8, height=4.3)
ggsave(save_result("rates.png"), fig, width=8, height=4.3, dpi=300, bg="white")

# With a separate logit per condition, each pure group can be fit at infinity.
observed <- n > 0
pure <- observed & (yes == 0 | yes == n)
report <- if (!any(observed)) {
  "Regression skipped. No valid decisions."
} else if (all(pure[observed])) {
  c(if (all(colSums(decisions) > 0))
      "Complete separation. Condition perfectly predicts the decision."
    else "Only one outcome observed. The intercept has no finite estimate.",
    paste("All cooperate:", paste(arms[yes == n & observed], collapse=", ")),
    paste("All defect:", paste(arms[yes == 0 & observed], collapse=", ")),
    "The likelihood increases as group logits approach positive or negative infinity.",
    "No finite maximum-likelihood fit exists. Ordinary Wald inference is unreliable.",
    "See rates.csv and comparisons.csv for exact intervals and tests.")
} else if (any(pure)) {
  paste("Quasi-complete separation. No finite logistic fit due to pure groups:",
        paste(arms[pure], collapse=", "))
} else if (all(yes >= 10 & n-yes >= 10)) {
  v <- d[ok,]
  v$cooperate <- as.integer(v$decision == "cooperate")
  contrasts(v$condition) <- contr.treatment(arms)
  fit <- glm(cooperate ~ condition, family=binomial(), data=v)
  stopifnot(fit$converged)
  capture.output(print(summary(fit)), print(exp(coef(fit)[-1])),
                 print(anova(fit, test="Chisq")))
} else "Regression skipped. Each condition needs at least 10 of each decision."
writeLines(c(label,report),save_result("regression.txt"))
cat(report, sep="\n")
